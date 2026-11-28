"""Catálogo de tipos de serviço (RF04, RN16)."""

from ..exceptions import ValidacaoError
from ..validacao import texto_obrigatorio, validar_duracao
from .base import EntidadeBase

#: Tipos iniciais exigidos por RF04 (nome, duração padrão em minutos).
TIPOS_INICIAIS = (
    ("Instalação", 180),
    ("Limpeza", 60),
    ("Manutenção", 90),
    ("Reparo", 120),
    ("Diagnóstico", 45),
)


class TipoServico(EntidadeBase):
    """Tipo de serviço oferecido, com duração padrão editável (RN16)."""

    def __init__(self, nome, duracao_padrao, ativo=True, id=None):
        super().__init__(id)
        self.nome = nome
        self.duracao_padrao = duracao_padrao
        self._ativo = bool(ativo)

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, valor):
        self._nome = texto_obrigatorio(valor, "nome do serviço")

    @property
    def duracao_padrao(self):
        """Duração padrão em minutos."""
        return self._duracao_padrao

    @duracao_padrao.setter
    def duracao_padrao(self, valor):
        self._duracao_padrao = validar_duracao(valor)

    @property
    def ativo(self):
        return self._ativo

    def inativar(self):
        self._ativo = False

    def reativar(self):
        self._ativo = True

    def __str__(self):
        return f"{self._nome} ({self._duracao_padrao} min)"

    def __repr__(self):
        return f"TipoServico(id={self._id!r}, nome={self._nome!r}, duracao_padrao={self._duracao_padrao})"

    def to_dict(self):
        return {
            "id": self._id,
            "nome": self._nome,
            "duracao_padrao": self._duracao_padrao,
            "ativo": self._ativo,
        }

    @classmethod
    def from_dict(cls, dados):
        if "nome" not in dados or "duracao_padrao" not in dados:
            raise ValidacaoError("Tipo de serviço incompleto nos dados.")
        return cls(dados["nome"], dados["duracao_padrao"], dados.get("ativo", True), id=dados.get("id"))
