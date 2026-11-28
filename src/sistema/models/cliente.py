"""Cliente, Endereço e Equipamento.

Relacionamentos (SRS 13.4):

* ``Cliente *-- Endereco``  : composição. O endereço só existe dentro do cliente
  e é destruído com ele (RF02).
* ``Cliente o-- Equipamento``: agregação. O equipamento pertence a um único
  cliente (RN02) e está vinculado a um dos endereços dele.
"""

import re
from enum import Enum

from ..exceptions import NaoEncontradoError, ValidacaoError
from ..validacao import (
    formatar_telefone,
    normalizar_telefone,
    texto_obrigatorio,
    validar_email,
)
from .base import EntidadeBase


class TipoCliente(Enum):
    FISICA = "fisica"
    JURIDICA = "juridica"


class Endereco(EntidadeBase):
    """Endereço de atendimento de um cliente (RF02)."""

    def __init__(self, logradouro, numero, bairro, cidade, estado, cep="", complemento="", id=None):
        super().__init__(id)
        self.logradouro = logradouro
        self.numero = numero
        self.bairro = bairro
        self.cidade = cidade
        self.estado = estado
        self.cep = cep
        self.complemento = complemento

    @property
    def logradouro(self):
        return self._logradouro

    @logradouro.setter
    def logradouro(self, valor):
        self._logradouro = texto_obrigatorio(valor, "logradouro")

    @property
    def numero(self):
        return self._numero

    @numero.setter
    def numero(self, valor):
        self._numero = texto_obrigatorio(valor, "número")

    @property
    def bairro(self):
        return self._bairro

    @bairro.setter
    def bairro(self, valor):
        self._bairro = texto_obrigatorio(valor, "bairro")

    @property
    def cidade(self):
        return self._cidade

    @cidade.setter
    def cidade(self, valor):
        self._cidade = texto_obrigatorio(valor, "cidade")

    @property
    def estado(self):
        return self._estado

    @estado.setter
    def estado(self, valor):
        uf = texto_obrigatorio(valor, "estado").upper()
        if not re.fullmatch(r"[A-Z]{2}", uf):
            raise ValidacaoError("O estado deve ser a sigla da UF (ex.: MA).")
        self._estado = uf

    @property
    def cep(self):
        return self._cep

    @cep.setter
    def cep(self, valor):
        digitos = re.sub(r"\D", "", str(valor or ""))
        if digitos and len(digitos) != 8:
            raise ValidacaoError("CEP inválido: informe 8 dígitos.")
        self._cep = digitos

    @property
    def complemento(self):
        return self._complemento

    @complemento.setter
    def complemento(self, valor):
        self._complemento = (valor or "").strip()

    @property
    def descricao(self):
        """Texto suficiente para identificar o endereço (RF02)."""
        comp = f" ({self._complemento})" if self._complemento else ""
        return (
            f"{self._logradouro}, {self._numero}{comp} - {self._bairro}, "
            f"{self._cidade}/{self._estado}"
        )

    def __str__(self):
        return self.descricao

    def __repr__(self):
        return f"Endereco(id={self._id!r}, {self.descricao!r})"

    def to_dict(self):
        return {
            "id": self._id,
            "logradouro": self._logradouro,
            "numero": self._numero,
            "bairro": self._bairro,
            "cidade": self._cidade,
            "estado": self._estado,
            "cep": self._cep,
            "complemento": self._complemento,
        }

    @classmethod
    def from_dict(cls, dados):
        return cls(
            dados["logradouro"], dados["numero"], dados["bairro"], dados["cidade"],
            dados["estado"], dados.get("cep", ""), dados.get("complemento", ""),
            id=dados.get("id"),
        )


class Equipamento(EntidadeBase):
    """Aparelho de ar-condicionado de um cliente (RF03, RN12)."""

    def __init__(self, tipo, marca, modelo, endereco_id, capacidade="", local_instalacao="",
                 numero_serie="", ativo=True, id=None):
        super().__init__(id)
        self.tipo = tipo
        self.marca = marca
        self.modelo = modelo
        self.endereco_id = endereco_id
        self.capacidade = capacidade
        self.local_instalacao = local_instalacao
        self.numero_serie = numero_serie
        self._ativo = bool(ativo)
        self._cliente_id = None  # definido por Cliente.adicionar_equipamento

    @property
    def tipo(self):
        return self._tipo

    @tipo.setter
    def tipo(self, valor):
        self._tipo = texto_obrigatorio(valor, "tipo")

    @property
    def marca(self):
        return self._marca

    @marca.setter
    def marca(self, valor):
        self._marca = texto_obrigatorio(valor, "marca")

    @property
    def modelo(self):
        return self._modelo

    @modelo.setter
    def modelo(self, valor):
        self._modelo = texto_obrigatorio(valor, "modelo")

    @property
    def endereco_id(self):
        return self._endereco_id

    @endereco_id.setter
    def endereco_id(self, valor):
        if valor is None:
            raise ValidacaoError("Todo equipamento deve estar vinculado a um endereço.")
        self._endereco_id = valor

    @property
    def capacidade(self):
        return self._capacidade

    @capacidade.setter
    def capacidade(self, valor):
        self._capacidade = (valor or "").strip()

    @property
    def local_instalacao(self):
        return self._local_instalacao

    @local_instalacao.setter
    def local_instalacao(self, valor):
        self._local_instalacao = (valor or "").strip()

    @property
    def numero_serie(self):
        return self._numero_serie

    @numero_serie.setter
    def numero_serie(self, valor):
        self._numero_serie = (valor or "").strip()

    @property
    def cliente_id(self):
        return self._cliente_id

    @property
    def ativo(self):
        return self._ativo

    def inativar(self):
        self._ativo = False

    def reativar(self):
        self._ativo = True

    def __str__(self):
        cap = f" {self._capacidade}" if self._capacidade else ""
        return f"{self._tipo} {self._marca} {self._modelo}{cap}"

    def __repr__(self):
        return f"Equipamento(id={self._id!r}, {str(self)!r}, ativo={self._ativo})"

    def to_dict(self):
        return {
            "id": self._id,
            "tipo": self._tipo,
            "marca": self._marca,
            "modelo": self._modelo,
            "endereco_id": self._endereco_id,
            "capacidade": self._capacidade,
            "local_instalacao": self._local_instalacao,
            "numero_serie": self._numero_serie,
            "ativo": self._ativo,
        }

    @classmethod
    def from_dict(cls, dados):
        return cls(
            dados["tipo"], dados["marca"], dados["modelo"], dados["endereco_id"],
            dados.get("capacidade", ""), dados.get("local_instalacao", ""),
            dados.get("numero_serie", ""), dados.get("ativo", True), id=dados.get("id"),
        )


class Cliente(EntidadeBase):
    """Cliente atendido pela JH Refrigeração (RF01, RN01)."""

    def __init__(self, nome, telefone, email=None, tipo=TipoCliente.FISICA, observacoes="",
                 ativo=True, id=None):
        super().__init__(id)
        self.nome = nome
        self.telefone = telefone
        self.email = email
        self.tipo = tipo
        self.observacoes = observacoes
        self._ativo = bool(ativo)
        self._enderecos = []
        self._equipamentos = []

    # --- atributos validados -------------------------------------------------
    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, valor):
        self._nome = texto_obrigatorio(valor, "nome")

    @property
    def telefone(self):
        """Somente dígitos (DDD + número)."""
        return self._telefone

    @telefone.setter
    def telefone(self, valor):
        self._telefone = normalizar_telefone(valor)

    @property
    def telefone_formatado(self):
        return formatar_telefone(self._telefone)

    @property
    def email(self):
        return self._email

    @email.setter
    def email(self, valor):
        self._email = validar_email(valor)

    @property
    def tipo(self):
        return self._tipo

    @tipo.setter
    def tipo(self, valor):
        try:
            self._tipo = valor if isinstance(valor, TipoCliente) else TipoCliente(valor)
        except ValueError:
            raise ValidacaoError("Tipo de cliente inválido (use 'fisica' ou 'juridica').") from None

    @property
    def observacoes(self):
        return self._observacoes

    @observacoes.setter
    def observacoes(self, valor):
        self._observacoes = (valor or "").strip()

    @property
    def ativo(self):
        return self._ativo

    def inativar(self):
        self._ativo = False

    def reativar(self):
        self._ativo = True

    # --- composição: endereços ----------------------------------------------
    @property
    def enderecos(self):
        return tuple(self._enderecos)

    def adicionar_endereco(self, endereco):
        if endereco.id is None:
            endereco.id = max((e.id for e in self._enderecos), default=0) + 1
        elif any(e.id == endereco.id for e in self._enderecos):
            raise ValidacaoError(f"Já existe um endereço com id {endereco.id} neste cliente.")
        self._enderecos.append(endereco)
        return endereco

    def obter_endereco(self, endereco_id):
        for e in self._enderecos:
            if e.id == endereco_id:
                return e
        raise NaoEncontradoError(f"Endereço {endereco_id} não pertence ao cliente {self._nome}.")

    def remover_endereco(self, endereco_id):
        endereco = self.obter_endereco(endereco_id)
        if any(eq.endereco_id == endereco_id for eq in self._equipamentos):
            raise ValidacaoError("Não é possível remover um endereço com equipamentos vinculados.")
        self._enderecos.remove(endereco)

    # --- agregação: equipamentos --------------------------------------------
    @property
    def equipamentos(self):
        return tuple(self._equipamentos)

    @property
    def equipamentos_ativos(self):
        return tuple(e for e in self._equipamentos if e.ativo)

    def adicionar_equipamento(self, equipamento):
        self.obter_endereco(equipamento.endereco_id)  # RN02: endereço do próprio cliente
        if equipamento.id is None:
            equipamento.id = max((e.id for e in self._equipamentos), default=0) + 1
        elif any(e.id == equipamento.id for e in self._equipamentos):
            raise ValidacaoError(f"Já existe um equipamento com id {equipamento.id} neste cliente.")
        equipamento._cliente_id = self._id
        self._equipamentos.append(equipamento)
        return equipamento

    def obter_equipamento(self, equipamento_id):
        for e in self._equipamentos:
            if e.id == equipamento_id:
                return e
        raise NaoEncontradoError(
            f"Equipamento {equipamento_id} não pertence ao cliente {self._nome}."
        )

    def remover_equipamento(self, equipamento_id):
        self._equipamentos.remove(self.obter_equipamento(equipamento_id))

    # --- métodos especiais ---------------------------------------------------
    def __str__(self):
        situacao = "" if self._ativo else " [inativo]"
        return f"{self._nome} - {self.telefone_formatado}{situacao}"

    def __repr__(self):
        return f"Cliente(id={self._id!r}, nome={self._nome!r}, telefone={self._telefone!r})"

    # --- serialização --------------------------------------------------------
    def to_dict(self):
        return {
            "id": self._id,
            "nome": self._nome,
            "telefone": self._telefone,
            "email": self._email,
            "tipo": self._tipo.value,
            "observacoes": self._observacoes,
            "ativo": self._ativo,
            "enderecos": [e.to_dict() for e in self._enderecos],
            "equipamentos": [e.to_dict() for e in self._equipamentos],
        }

    @classmethod
    def from_dict(cls, dados):
        cliente = cls(
            dados["nome"], dados["telefone"], dados.get("email"),
            dados.get("tipo", TipoCliente.FISICA.value), dados.get("observacoes", ""),
            dados.get("ativo", True), id=dados.get("id"),
        )
        for e in dados.get("enderecos", []):
            cliente.adicionar_endereco(Endereco.from_dict(e))
        for e in dados.get("equipamentos", []):
            cliente.adicionar_equipamento(Equipamento.from_dict(e))
        return cliente
