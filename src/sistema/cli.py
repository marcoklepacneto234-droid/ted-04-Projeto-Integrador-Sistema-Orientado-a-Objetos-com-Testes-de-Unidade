"""Interface de linha de comando (menu de texto) do sistema.

Executar com ``python -m sistema``. O caminho do arquivo de dados pode ser
trocado com a variável de ambiente ``SISTEMA_DADOS`` (padrão: ``data/sistema.json``).
"""

import getpass
import os
from datetime import date, datetime

from .exceptions import ErroDeDominio
from .models import Perfil, StatusAtendimento, TipoCliente
from .persistence import Armazenamento, RepositorioJSON
from .services import (
    AgendaService,
    AuthService,
    CatalogoService,
    ClienteService,
    EnviadorEmailConsole,
)

CAMINHO_PADRAO = os.path.join("data", "sistema.json")
DIAS_SEMANA = ("seg", "ter", "qua", "qui", "sex", "sáb", "dom")


def ler_data(texto):
    """Aceita ``dd/mm/aaaa`` (ou vazio = hoje)."""
    texto = texto.strip()
    return date.today() if not texto else datetime.strptime(texto, "%d/%m/%Y").date()


def ler_data_hora(texto):
    """Aceita ``dd/mm/aaaa HH:MM``."""
    return datetime.strptime(texto.strip(), "%d/%m/%Y %H:%M")


class Aplicacao:
    def __init__(self, caminho=None, entrada=input, saida=print, senha=getpass.getpass):
        self.db = Armazenamento(RepositorioJSON(caminho or os.environ.get("SISTEMA_DADOS", CAMINHO_PADRAO)))
        self.db.carregar()
        self.auth = AuthService(self.db, EnviadorEmailConsole())
        self.catalogo = CatalogoService(self.db)
        self.clientes = ClienteService(self.db)
        self.agenda = AgendaService(self.db)
        self._in, self._out, self._senha = entrada, saida, senha
        self.sessao = None

    # --- utilidades ----------------------------------------------------------
    def perguntar(self, rotulo):
        return self._in(f"{rotulo}: ").strip()

    def _lista_agenda(self, agenda):
        if not len(agenda):
            self._out("  (nenhum atendimento)")
        for a in agenda:
            cliente = self.db.clientes.get(a.cliente_id)
            endereco = cliente.obter_endereco(a.endereco_id) if cliente else "?"
            self._out(f"  {a}\n      Cliente: {cliente.nome if cliente else '?'} | {endereco}")

    @property
    def ator(self):
        return self.auth.validar_sessao(self.sessao)

    # --- fluxo ---------------------------------------------------------------
    def login(self):
        if not self.db.usuarios:
            self._out("Nenhum usuário cadastrado. Execute: python scripts/seed.py")
            return False
        for _ in range(3):
            email = self.perguntar("E-mail (ou 'esqueci')")
            if email.lower() == "esqueci":
                self.recuperar_senha()
                continue
            try:
                self.sessao = self.auth.autenticar(email, self._senha("Senha: "))
                self._out(f"Bem-vindo(a), {self.sessao.usuario.nome}!")
                return True
            except ErroDeDominio as erro:
                self._out(f"Erro: {erro}")
        return False

    def recuperar_senha(self):
        token = self.auth.solicitar_recuperacao_senha(self.perguntar("E-mail cadastrado"))
        self._out("Se o e-mail estiver cadastrado, enviamos as instruções.")
        if token:
            try:
                self.auth.redefinir_senha(self.perguntar("Código recebido"), self._senha("Nova senha: "))
                self._out("Senha redefinida.")
            except ErroDeDominio as erro:
                self._out(f"Erro: {erro}")

    def tela_inicial(self):
        tela = self.agenda.tela_inicial(self.ator)
        self._out(f"\n== Hoje ({tela.dia:%d/%m/%Y}) ==")
        self._lista_agenda(tela.do_dia)
        if len(tela.pendentes_anteriores):
            self._out("\n!! PENDENTES DE DIAS ANTERIORES !!")
            self._lista_agenda(tela.pendentes_anteriores)

    def ver_agenda_dia(self):
        dia = ler_data(self.perguntar("Dia (dd/mm/aaaa, vazio = hoje)"))
        self._lista_agenda(self.agenda.agenda_dia(self.ator, dia))

    def ver_agenda_semana(self):
        dia = ler_data(self.perguntar("Dia da semana (dd/mm/aaaa, vazio = hoje)"))
        for data, faixas in self.agenda.ocupacao_semana(self.ator, dia).items():
            linha = " ".join(f"{i:%H}h:{'X' if s == 'ocupado' else '.'}" for i, _, s in faixas)
            self._out(f"  {DIAS_SEMANA[data.weekday()]} {data:%d/%m}  {linha}")

    def buscar_cliente(self):
        resultados = self.clientes.buscar_clientes(self.ator, self.perguntar("Nome, telefone ou endereço"))
        if not resultados:
            self._out("Nenhum cliente encontrado.")
            if self.perguntar("Cadastrar novo cliente? (s/n)").lower() == "s":
                self.cadastrar_cliente()
            return
        for r in resultados:
            ultimo = f"{r.ultimo_atendimento:%d/%m/%Y}" if r.ultimo_atendimento else "—"
            self._out(f"  [{r.cliente.id}] {r.nome} | {r.telefone} | último atendimento: {ultimo}")

    def cadastrar_cliente(self):
        cliente, alertas = self.clientes.cadastrar_cliente(
            self.ator, self.perguntar("Nome"), self.perguntar("Telefone"),
            self.perguntar("E-mail (opcional)") or None,
            TipoCliente.JURIDICA if self.perguntar("Pessoa jurídica? (s/n)").lower() == "s" else TipoCliente.FISICA,
        )
        for alerta in alertas:
            self._out(f"  Atenção: {alerta}")
        self._out(f"Cliente cadastrado: {cliente} (id {cliente.id})")
        if self.perguntar("Cadastrar endereço agora? (s/n)").lower() == "s":
            end = self.clientes.adicionar_endereco(
                self.ator, cliente.id, self.perguntar("Logradouro"), self.perguntar("Número"),
                self.perguntar("Bairro"), self.perguntar("Cidade"), self.perguntar("UF"))
            self._out(f"Endereço cadastrado: {end} (id {end.id})")

    def novo_agendamento(self):
        cliente = self.clientes.consultar_cliente(self.ator, int(self.perguntar("ID do cliente")))
        for e in cliente.enderecos:
            self._out(f"  Endereço [{e.id}] {e}")
        endereco_id = int(self.perguntar("ID do endereço"))
        for q in cliente.equipamentos_ativos:
            self._out(f"  Equipamento [{q.id}] {q}")
        equip = self.perguntar("ID do equipamento (vazio = nenhum)")
        for t in self.catalogo.listar(self.ator):
            self._out(f"  Serviço [{t.id}] {t}")
        tipo_id = int(self.perguntar("ID do serviço"))
        inicio = ler_data_hora(self.perguntar("Início (dd/mm/aaaa HH:MM)"))
        duracao = self.perguntar("Duração em minutos (vazio = padrão)")
        resultado = self.agenda.criar_agendamento(
            self.ator, cliente.id, endereco_id, tipo_id, inicio,
            int(duracao) if duracao else None, int(equip) if equip else None)
        self._out(f"Agendado: {resultado.atendimento}")
        for alerta in resultado.alertas:
            self._out(f"  Atenção: {alerta}")

    def atualizar_status(self):
        atendimento_id = int(self.perguntar("ID do atendimento"))
        opcoes = ", ".join(s.value for s in StatusAtendimento)
        novo = self.perguntar(f"Novo status ({opcoes})")
        motivo = self.perguntar("Motivo (obrigatório para Pendente/Cancelado)")
        a = self.agenda.atualizar_status(self.ator, atendimento_id, novo, motivo)
        self._out(f"Atualizado: {a}")

    def registrar_tecnico(self):
        atendimento_id = int(self.perguntar("ID do atendimento"))
        pecas = [p for p in self.perguntar("Peças (separadas por vírgula)").split(",")]
        self.agenda.registrar_tecnico(
            self.ator, atendimento_id, self.perguntar("Diagnóstico"),
            self.perguntar("Serviço realizado"), pecas, self.perguntar("Observações"))
        self._out("Registro técnico salvo.")

    def ver_historico(self):
        cliente_id = int(self.perguntar("ID do cliente"))
        historico = self.agenda.historico(self.ator, cliente_id=cliente_id)
        self._lista_agenda(historico)
        for a in historico:
            for r in a.registros:
                self._out(f"      [{r.data_hora:%d/%m %H:%M}] {r.diagnostico} | {r.servico_realizado} | {', '.join(r.pecas)}")

    def cadastrar_colaborador(self):
        u = self.auth.cadastrar_usuario(self.ator, self.perguntar("Nome"), self.perguntar("E-mail"),
                                        self._senha("Senha: "), Perfil.COLABORADOR)
        self._out(f"Colaborador cadastrado: {u}")

    # --- laço principal ------------------------------------------------------
    MENU = (
        ("1", "Tela inicial", "tela_inicial"),
        ("2", "Agenda do dia", "ver_agenda_dia"),
        ("3", "Agenda da semana", "ver_agenda_semana"),
        ("4", "Buscar cliente", "buscar_cliente"),
        ("5", "Cadastrar cliente", "cadastrar_cliente"),
        ("6", "Novo agendamento", "novo_agendamento"),
        ("7", "Atualizar status", "atualizar_status"),
        ("8", "Registrar serviço executado", "registrar_tecnico"),
        ("9", "Histórico do cliente", "ver_historico"),
        ("10", "Cadastrar colaborador (admin)", "cadastrar_colaborador"),
    )

    def executar(self):
        if not self.login():
            return 1
        self.tela_inicial()
        acoes = {codigo: nome for codigo, _, nome in self.MENU}
        while True:
            self._out("\n--- Menu ---")
            for codigo, rotulo, _ in self.MENU:
                self._out(f" {codigo}. {rotulo}")
            self._out(" 0. Sair")
            escolha = self.perguntar("Opção")
            if escolha == "0":
                return 0
            metodo = acoes.get(escolha)
            if metodo is None:
                self._out("Opção inválida.")
                continue
            try:
                getattr(self, metodo)()
            except ErroDeDominio as erro:
                self._out(f"Erro: {erro}")
            except ValueError as erro:
                self._out(f"Entrada inválida: {erro}")


def main():
    try:
        return Aplicacao().executar()
    except (KeyboardInterrupt, EOFError):
        print("\nEncerrado.")
        return 0
