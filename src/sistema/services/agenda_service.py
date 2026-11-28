"""Agendamento, atendimentos e histórico (RF05–RF11, RF14–RF16)."""

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from ..exceptions import (
    ConflitoHorarioError,
    NaoEncontradoError,
    PermissaoNegadaError,
    ValidacaoError,
)
from ..models import Agenda, Atendimento, ItemServico, StatusAtendimento
from .permissoes import exigir

_STATUS_FINAIS = (StatusAtendimento.CONCLUIDO, StatusAtendimento.CANCELADO)


@dataclass
class ResultadoAgendamento:
    atendimento: Atendimento
    alertas: list = field(default_factory=list)


@dataclass
class TelaInicial:
    """RF16: compromissos do dia (por horário) e pendências de dias anteriores."""

    dia: date
    do_dia: Agenda
    pendentes_anteriores: Agenda


class AgendaService:
    def __init__(self, db):
        self._db = db

    # --- apoio ---------------------------------------------------------------
    def _do_profissional(self, usuario_id, ignorar_id=None):
        return sorted(a for a in self._db.atendimentos.values()
                      if a.usuario_id == usuario_id and a.ocupa_horario and a.id != ignorar_id)

    def _obter_visivel(self, ator, atendimento_id):
        atendimento = self._db.obter_atendimento(atendimento_id)
        if not ator.ativo or not ator.pode_visualizar(atendimento):
            raise PermissaoNegadaError("Você não tem acesso a este atendimento.")
        return atendimento

    # --- RF06 / RN04 ---------------------------------------------------------
    def encontrar_conflitos(self, usuario_id, inicio, duracao_min, ignorar_id=None):
        fim = inicio + timedelta(minutes=duracao_min)
        return [a for a in self._do_profissional(usuario_id, ignorar_id)
                if a.sobrepoe_janela(inicio, fim)]

    def proximo_horario_disponivel(self, usuario_id, a_partir_de, duracao_min, ignorar_id=None):
        """Primeiro início livre >= ``a_partir_de`` que comporta ``duracao_min``."""
        ocupados = self._do_profissional(usuario_id, ignorar_id)
        candidato = a_partir_de
        mudou = True
        while mudou:
            mudou = False
            fim = candidato + timedelta(minutes=duracao_min)
            for a in ocupados:
                if a.sobrepoe_janela(candidato, fim):
                    candidato = a.fim
                    fim = candidato + timedelta(minutes=duracao_min)
                    mudou = True
        return candidato

    def _verificar_conflito(self, usuario_id, inicio, duracao_min, ignorar_id=None):
        conflitos = self.encontrar_conflitos(usuario_id, inicio, duracao_min, ignorar_id)
        if conflitos:
            conflito = conflitos[0]
            sugestao = self.proximo_horario_disponivel(usuario_id, inicio, duracao_min, ignorar_id)
            raise ConflitoHorarioError(
                f"Conflito com o atendimento {conflito}. "
                f"Próximo horário disponível: {sugestao:%d/%m/%Y %H:%M}.",
                conflitante=conflito, sugestao=sugestao,
            )

    # --- RF14 / RN05 ---------------------------------------------------------
    def alertas_deslocamento(self, usuario_id, endereco_id, inicio, duracao_min, ignorar_id=None):
        """Alerta (sem bloquear) quando o intervalo para o vizinho em outro endereço é curto."""
        minimo = timedelta(minutes=self._db.config["tempo_deslocamento_min"])
        fim = inicio + timedelta(minutes=duracao_min)
        outros = self._do_profissional(usuario_id, ignorar_id)
        anteriores = [a for a in outros if a.fim <= inicio]
        seguintes = [a for a in outros if a.inicio >= fim]
        alertas = []
        if anteriores:
            ant = max(anteriores, key=lambda a: a.fim)
            if ant.endereco_id != endereco_id and inicio - ant.fim < minimo:
                alertas.append(
                    f"Intervalo insuficiente para deslocamento: apenas {(inicio - ant.fim).seconds // 60} "
                    f"min após o atendimento anterior em outro endereço (mínimo {int(minimo.total_seconds() // 60)} min)."
                )
        if seguintes:
            seg = min(seguintes, key=lambda a: a.inicio)
            if seg.endereco_id != endereco_id and seg.inicio - fim < minimo:
                alertas.append(
                    f"Intervalo insuficiente para deslocamento: apenas {(seg.inicio - fim).seconds // 60} "
                    f"min até o próximo atendimento em outro endereço (mínimo {int(minimo.total_seconds() // 60)} min)."
                )
        return alertas

    # --- RF05 ----------------------------------------------------------------
    def criar_agendamento(self, ator, cliente_id, endereco_id, tipo_servico_id, inicio,
                          duracao_min=None, equipamento_id=None, usuario_id=None):
        exigir(ator, "agenda")
        cliente = self._db.obter_cliente(cliente_id)
        if not cliente.ativo:
            raise ValidacaoError("Não é possível agendar para um cliente inativo.")
        cliente.obter_endereco(endereco_id)
        if equipamento_id is not None:
            equipamento = cliente.obter_equipamento(equipamento_id)
            if not equipamento.ativo:
                raise ValidacaoError("O equipamento selecionado está inativo.")
            if equipamento.endereco_id != endereco_id:
                raise ValidacaoError("O equipamento não está vinculado ao endereço escolhido.")
        tipo = self._db.obter_tipo_servico(tipo_servico_id)
        if not tipo.ativo:
            raise ValidacaoError(f"O serviço '{tipo.nome}' está inativo.")
        responsavel = self._db.obter_usuario(usuario_id if usuario_id is not None else ator.id)
        if not responsavel.ativo:
            raise ValidacaoError("O profissional responsável está inativo.")
        duracao = tipo.duracao_padrao if duracao_min is None else duracao_min  # RF04
        atendimento = Atendimento(
            cliente_id, endereco_id, responsavel.id, inicio, duracao,
            [ItemServico(tipo.id, tipo.nome, duracao)], equipamento_id,
        )
        self._verificar_conflito(responsavel.id, inicio, atendimento.duracao_min)
        alertas = self.alertas_deslocamento(responsavel.id, endereco_id, inicio, atendimento.duracao_min)
        atendimento.id = self._db.proximo_id("atendimentos")
        self._db.atendimentos[atendimento.id] = atendimento
        self._db.salvar()
        return ResultadoAgendamento(atendimento, alertas)

    # --- RF08 ----------------------------------------------------------------
    def alterar_horario(self, ator, atendimento_id, novo_inicio, nova_duracao=None, agora=None):
        exigir(ator, "agenda")
        atendimento = self._obter_visivel(ator, atendimento_id)
        duracao = atendimento.duracao_min if nova_duracao is None else nova_duracao
        if not isinstance(novo_inicio, datetime):
            raise ValidacaoError("O novo início deve ser uma data e hora válidas.")
        self._verificar_conflito(atendimento.usuario_id, novo_inicio, duracao, atendimento.id)
        atendimento.reagendar(novo_inicio, ator.id, nova_duracao, agora)
        alertas = self.alertas_deslocamento(atendimento.usuario_id, atendimento.endereco_id,
                                            atendimento.inicio, atendimento.duracao_min, atendimento.id)
        self._db.salvar()
        return ResultadoAgendamento(atendimento, alertas)

    def cancelar(self, ator, atendimento_id, motivo, agora=None):
        exigir(ator, "agenda")
        atendimento = self._obter_visivel(ator, atendimento_id)
        atendimento.cancelar(motivo, ator.id, agora)
        self._db.salvar()
        return atendimento

    # --- RF09 / RF10 ---------------------------------------------------------
    def atualizar_status(self, ator, atendimento_id, novo_status, motivo=None, agora=None):
        exigir(ator, "atendimentos")
        atendimento = self._obter_visivel(ator, atendimento_id)
        atendimento.mudar_status(novo_status, ator.id, motivo, agora)
        self._db.salvar()
        return atendimento

    def registrar_tecnico(self, ator, atendimento_id, diagnostico="", servico_realizado="",
                          pecas=(), observacoes="", agora=None):
        exigir(ator, "atendimentos")
        atendimento = self._obter_visivel(ator, atendimento_id)
        registro = atendimento.registrar_tecnico(diagnostico, servico_realizado, pecas,
                                                 observacoes, ator.id, agora)
        self._db.salvar()
        return registro

    def obter_atendimento(self, ator, atendimento_id):
        exigir(ator, "atendimentos")
        return self._obter_visivel(ator, atendimento_id)

    # --- RF07 / RF15 / RF16 --------------------------------------------------
    def _agenda_do_ator(self, ator):
        exigir(ator, "atendimentos")
        return Agenda(self._db.atendimentos.values()).visiveis_para(ator)

    def agenda_dia(self, ator, dia, status=()):
        return self._agenda_do_ator(ator).do_dia(dia).por_status(*status)

    def agenda_semana(self, ator, dia_referencia, status=()):
        """Dicionário ``data -> Agenda`` de segunda a domingo."""
        semana = self._agenda_do_ator(ator).da_semana(dia_referencia).por_status(*status)
        if isinstance(dia_referencia, datetime):
            dia_referencia = dia_referencia.date()
        segunda = dia_referencia - timedelta(days=dia_referencia.weekday())
        return {segunda + timedelta(days=i): semana.do_dia(segunda + timedelta(days=i))
                for i in range(7)}

    def ocupacao_semana(self, ator, dia_referencia, hora_inicio=8, hora_fim=18):
        """Horários ocupados/livres por dia (RF07)."""
        agenda = self._agenda_do_ator(ator)
        if isinstance(dia_referencia, datetime):
            dia_referencia = dia_referencia.date()
        segunda = dia_referencia - timedelta(days=dia_referencia.weekday())
        return {segunda + timedelta(days=i):
                agenda.ocupacao(segunda + timedelta(days=i), hora_inicio, hora_fim)
                for i in range(7)}

    def tela_inicial(self, ator, hoje=None):
        hoje = hoje or date.today()
        agenda = self._agenda_do_ator(ator)
        anteriores = Agenda(a for a in agenda.por_status(StatusAtendimento.PENDENTE)
                            if a.inicio.date() < hoje)
        do_dia = Agenda(a for a in agenda.do_dia(hoje) if a.ocupa_horario)
        return TelaInicial(hoje, do_dia, anteriores)

    # --- RF11 ----------------------------------------------------------------
    def historico(self, ator, cliente_id=None, equipamento_id=None, tipo_servico_id=None,
                  de=None, ate=None):
        """Atendimentos finalizados (concluídos ou cancelados), do mais recente ao mais antigo."""
        exigir(ator, "historico")
        if cliente_id is None and equipamento_id is None:
            raise ValidacaoError("Informe o cliente ou o equipamento para consultar o histórico.")
        if cliente_id is not None:
            self._db.obter_cliente(cliente_id)
        resultado = []
        for a in self._db.atendimentos.values():
            if a.status not in _STATUS_FINAIS or not ator.pode_visualizar(a):
                continue
            if cliente_id is not None and a.cliente_id != cliente_id:
                continue
            if equipamento_id is not None and a.equipamento_id != equipamento_id:
                continue
            if tipo_servico_id is not None and not any(i.tipo_servico_id == tipo_servico_id for i in a.itens):
                continue
            if de is not None and a.inicio.date() < de:
                continue
            if ate is not None and a.inicio.date() > ate:
                continue
            resultado.append(a)
        return sorted(resultado, reverse=True)
