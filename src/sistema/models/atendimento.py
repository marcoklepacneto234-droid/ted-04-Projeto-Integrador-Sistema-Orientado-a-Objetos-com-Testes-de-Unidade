"""Atendimento (agendamento + execução) e seus componentes.

Relacionamentos:

* ``Atendimento *-- ItemServico``          (composição, 1..*)
* ``Atendimento *-- RegistroTecnico``      (composição, 0..*; imutáveis, RN11)
* ``Atendimento *-- AlteracaoHistorico``   (composição, 0..*; RN08)
* ``Atendimento --> Cliente/Endereco/Equipamento/Usuario`` (associação por id)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import Enum

from ..exceptions import TransicaoInvalidaError, ValidacaoError
from ..validacao import texto_obrigatorio, validar_duracao
from .base import EntidadeBase


class StatusAtendimento(Enum):
    AGENDADO = "Agendado"
    EM_ANDAMENTO = "Em andamento"
    PENDENTE = "Pendente"
    CONCLUIDO = "Concluído"
    CANCELADO = "Cancelado"


#: RN06 - transições permitidas.
TRANSICOES = {
    StatusAtendimento.AGENDADO: {StatusAtendimento.EM_ANDAMENTO, StatusAtendimento.CANCELADO},
    StatusAtendimento.EM_ANDAMENTO: {StatusAtendimento.CONCLUIDO, StatusAtendimento.PENDENTE},
    StatusAtendimento.PENDENTE: {StatusAtendimento.AGENDADO, StatusAtendimento.CANCELADO},
    StatusAtendimento.CONCLUIDO: set(),
    StatusAtendimento.CANCELADO: set(),
}


def _dt(valor):
    return valor.isoformat(timespec="seconds")


@dataclass(frozen=True)
class ItemServico:
    tipo_servico_id: int
    nome: str
    duracao_min: int

    def __post_init__(self):
        texto_obrigatorio(self.nome, "nome do serviço")
        validar_duracao(self.duracao_min)

    def to_dict(self):
        return {"tipo_servico_id": self.tipo_servico_id, "nome": self.nome,
                "duracao_min": self.duracao_min}

    @classmethod
    def from_dict(cls, d):
        return cls(d["tipo_servico_id"], d["nome"], d["duracao_min"])


@dataclass(frozen=True)
class RegistroTecnico:
    """Registro técnico imutável (RF10, RN11): correções viram novos registros."""

    data_hora: datetime
    diagnostico: str = ""
    servico_realizado: str = ""
    pecas: tuple = ()
    observacoes: str = ""
    usuario_id: int = None

    def __post_init__(self):
        object.__setattr__(self, "pecas", tuple(str(p).strip() for p in self.pecas if str(p).strip()))
        for campo in ("diagnostico", "servico_realizado", "observacoes"):
            object.__setattr__(self, campo, (getattr(self, campo) or "").strip())
        if not (self.diagnostico or self.servico_realizado or self.pecas or self.observacoes):
            raise ValidacaoError("O registro técnico precisa ter ao menos um campo preenchido.")

    def to_dict(self):
        return {"data_hora": _dt(self.data_hora), "diagnostico": self.diagnostico,
                "servico_realizado": self.servico_realizado, "pecas": list(self.pecas),
                "observacoes": self.observacoes, "usuario_id": self.usuario_id}

    @classmethod
    def from_dict(cls, d):
        return cls(datetime.fromisoformat(d["data_hora"]), d.get("diagnostico", ""),
                   d.get("servico_realizado", ""), tuple(d.get("pecas", ())),
                   d.get("observacoes", ""), d.get("usuario_id"))


@dataclass(frozen=True)
class AlteracaoHistorico:
    """Registro de auditoria de uma alteração (RF08, RN08)."""

    data_hora: datetime
    campo: str
    valor_anterior: str
    valor_novo: str
    usuario_id: int = None
    motivo: str = ""

    def to_dict(self):
        return {"data_hora": _dt(self.data_hora), "campo": self.campo,
                "valor_anterior": self.valor_anterior, "valor_novo": self.valor_novo,
                "usuario_id": self.usuario_id, "motivo": self.motivo}

    @classmethod
    def from_dict(cls, d):
        return cls(datetime.fromisoformat(d["data_hora"]), d["campo"], d["valor_anterior"],
                   d["valor_novo"], d.get("usuario_id"), d.get("motivo", ""))


class Atendimento(EntidadeBase):
    """Agendamento de um serviço e o registro de sua execução."""

    def __init__(self, cliente_id, endereco_id, usuario_id, inicio, duracao_min, itens,
                 equipamento_id=None, id=None):
        super().__init__(id)
        # RN03: cliente, endereço, serviço, data, horário de início e duração
        for nome, valor in (("cliente", cliente_id), ("endereço", endereco_id),
                            ("profissional responsável", usuario_id)):
            if valor is None:
                raise ValidacaoError(f"O agendamento exige {nome}.")
        if not isinstance(inicio, datetime):
            raise ValidacaoError("O início do agendamento deve ser uma data e hora válidas.")
        itens = tuple(itens or ())
        if not itens:
            raise ValidacaoError("O agendamento exige ao menos um serviço.")
        self._cliente_id = cliente_id
        self._endereco_id = endereco_id
        self._usuario_id = usuario_id
        self._equipamento_id = equipamento_id
        self._inicio = inicio
        self._duracao_min = validar_duracao(duracao_min)
        self._itens = itens
        self._status = StatusAtendimento.AGENDADO  # RF05: status inicial automático
        self._motivo_cancelamento = ""
        self._motivo_pendencia = ""
        self._registros = []
        self._alteracoes = []

    # --- leitura -------------------------------------------------------------
    cliente_id = property(lambda self: self._cliente_id)
    endereco_id = property(lambda self: self._endereco_id)
    usuario_id = property(lambda self: self._usuario_id)
    equipamento_id = property(lambda self: self._equipamento_id)
    inicio = property(lambda self: self._inicio)
    duracao_min = property(lambda self: self._duracao_min)
    itens = property(lambda self: self._itens)
    status = property(lambda self: self._status)
    motivo_cancelamento = property(lambda self: self._motivo_cancelamento)
    motivo_pendencia = property(lambda self: self._motivo_pendencia)
    registros = property(lambda self: tuple(self._registros))
    alteracoes = property(lambda self: tuple(self._alteracoes))

    @property
    def fim(self):
        return self._inicio + timedelta(minutes=self._duracao_min)

    @property
    def resumo_servicos(self):
        return ", ".join(i.nome for i in self._itens)

    @property
    def ocupa_horario(self):
        """Cancelados não geram conflito (RN04)."""
        return self._status is not StatusAtendimento.CANCELADO

    def sobrepoe_janela(self, inicio, fim):
        return self._inicio < fim and inicio < self.fim

    def sobrepoe(self, outro):
        return self.sobrepoe_janela(outro.inicio, outro.fim)

    # --- comportamentos ------------------------------------------------------
    def _registrar_alteracao(self, campo, anterior, novo, usuario_id, agora, motivo=""):
        self._alteracoes.append(
            AlteracaoHistorico(agora or datetime.now(), campo, str(anterior), str(novo),
                               usuario_id, motivo)
        )

    def mudar_status(self, novo, usuario_id=None, motivo=None, agora=None):
        """Aplica uma transição respeitando RN06, RN07 e RN09."""
        try:
            novo = novo if isinstance(novo, StatusAtendimento) else StatusAtendimento(novo)
        except ValueError:
            raise ValidacaoError(f"Status inválido: {novo!r}.") from None
        if novo not in TRANSICOES[self._status]:
            raise TransicaoInvalidaError(
                f"Transição não permitida: {self._status.value} → {novo.value}."
            )
        motivo = (motivo or "").strip()
        if novo is StatusAtendimento.CANCELADO:
            if not motivo:
                raise ValidacaoError("O cancelamento exige um motivo.")
            self._motivo_cancelamento = motivo
        elif novo is StatusAtendimento.PENDENTE:
            if not motivo:
                raise ValidacaoError("Informe o motivo para marcar o atendimento como Pendente.")
            self._motivo_pendencia = motivo
        elif novo is StatusAtendimento.CONCLUIDO:
            if not any(r.servico_realizado for r in self._registros):
                raise ValidacaoError("Descreva o serviço realizado antes de concluir o atendimento.")
        anterior = self._status
        self._status = novo
        self._registrar_alteracao("status", anterior.value, novo.value, usuario_id, agora, motivo)

    def cancelar(self, motivo, usuario_id=None, agora=None):
        self.mudar_status(StatusAtendimento.CANCELADO, usuario_id, motivo, agora)

    def reagendar(self, novo_inicio, usuario_id=None, nova_duracao=None, agora=None):
        """Altera data/horário (e opcionalmente duração), registrando a alteração (RN08)."""
        if self._status not in (StatusAtendimento.AGENDADO, StatusAtendimento.PENDENTE):
            raise TransicaoInvalidaError(
                f"Não é possível alterar o horário de um atendimento {self._status.value}."
            )
        if not isinstance(novo_inicio, datetime):
            raise ValidacaoError("O novo início deve ser uma data e hora válidas.")
        if nova_duracao is not None:
            nova_duracao = validar_duracao(nova_duracao)
        agora = agora or datetime.now()
        if novo_inicio != self._inicio:
            self._registrar_alteracao("inicio", _dt(self._inicio), _dt(novo_inicio), usuario_id, agora)
            self._inicio = novo_inicio
        if nova_duracao is not None and nova_duracao != self._duracao_min:
            self._registrar_alteracao("duracao_min", self._duracao_min, nova_duracao, usuario_id, agora)
            self._duracao_min = nova_duracao

    def registrar_tecnico(self, diagnostico="", servico_realizado="", pecas=(), observacoes="",
                          usuario_id=None, agora=None):
        """Adiciona um registro técnico imutável com data/hora automática (RF10)."""
        if self._status in (StatusAtendimento.AGENDADO, StatusAtendimento.CANCELADO):
            raise TransicaoInvalidaError(
                f"Não é possível registrar dados técnicos em atendimento {self._status.value}."
            )
        registro = RegistroTecnico(agora or datetime.now(), diagnostico, servico_realizado,
                                   tuple(pecas), observacoes, usuario_id)
        self._registros.append(registro)
        return registro

    # --- métodos especiais ---------------------------------------------------
    def __lt__(self, outro):
        if not isinstance(outro, Atendimento):
            return NotImplemented
        return self._inicio < outro._inicio

    def __str__(self):
        return (f"#{self._id} {self._inicio:%d/%m/%Y %H:%M}-{self.fim:%H:%M} "
                f"{self.resumo_servicos} [{self._status.value}]")

    def __repr__(self):
        return (f"Atendimento(id={self._id!r}, cliente_id={self._cliente_id!r}, "
                f"inicio={_dt(self._inicio)!r}, status={self._status.value!r})")

    # --- serialização --------------------------------------------------------
    def to_dict(self):
        return {
            "id": self._id, "cliente_id": self._cliente_id, "endereco_id": self._endereco_id,
            "equipamento_id": self._equipamento_id, "usuario_id": self._usuario_id,
            "inicio": _dt(self._inicio), "duracao_min": self._duracao_min,
            "status": self._status.value, "motivo_cancelamento": self._motivo_cancelamento,
            "motivo_pendencia": self._motivo_pendencia,
            "itens": [i.to_dict() for i in self._itens],
            "registros": [r.to_dict() for r in self._registros],
            "alteracoes": [a.to_dict() for a in self._alteracoes],
        }

    @classmethod
    def from_dict(cls, d):
        at = cls(d["cliente_id"], d["endereco_id"], d["usuario_id"],
                 datetime.fromisoformat(d["inicio"]), d["duracao_min"],
                 [ItemServico.from_dict(i) for i in d["itens"]],
                 d.get("equipamento_id"), id=d.get("id"))
        at._status = StatusAtendimento(d.get("status", StatusAtendimento.AGENDADO.value))
        at._motivo_cancelamento = d.get("motivo_cancelamento", "")
        at._motivo_pendencia = d.get("motivo_pendencia", "")
        at._registros = [RegistroTecnico.from_dict(r) for r in d.get("registros", [])]
        at._alteracoes = [AlteracaoHistorico.from_dict(a) for a in d.get("alteracoes", [])]
        return at
