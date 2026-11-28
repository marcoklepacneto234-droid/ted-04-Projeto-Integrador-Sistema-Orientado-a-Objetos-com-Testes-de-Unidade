"""Usuários e perfis de acesso (RF13, RF17, RN13).

Hierarquia::

    Usuario (abstrata)
    ├── Profissional
    │   └── Administrador   (inicialmente o próprio profissional, SRS seção 6)
    └── Colaborador

``permissoes`` e ``pode_visualizar`` são abstratos em ``Usuario`` e
sobrescritos em cada perfil (polimorfismo).
"""

import hashlib
import hmac
import secrets
from abc import abstractmethod
from enum import Enum

from ..exceptions import ValidacaoError
from ..validacao import texto_obrigatorio, validar_email
from .base import EntidadeBase

_ITERACOES = 100_000
TAMANHO_MINIMO_SENHA = 6


class Perfil(Enum):
    PROFISSIONAL = "profissional"
    COLABORADOR = "colaborador"
    ADMINISTRADOR = "administrador"


def gerar_hash_senha(senha, salt=None):
    """PBKDF2-SHA256 com salt aleatório. Formato: ``pbkdf2$iter$salt$hash`` (RNF03)."""
    if senha is None or len(str(senha)) < TAMANHO_MINIMO_SENHA:
        raise ValidacaoError(f"A senha deve ter ao menos {TAMANHO_MINIMO_SENHA} caracteres.")
    salt = salt or secrets.token_hex(16)
    derivado = hashlib.pbkdf2_hmac("sha256", str(senha).encode(), salt.encode(), _ITERACOES)
    return f"pbkdf2${_ITERACOES}${salt}${derivado.hex()}"


def conferir_senha(senha, hash_armazenado):
    try:
        _, iteracoes, salt, esperado = hash_armazenado.split("$")
        derivado = hashlib.pbkdf2_hmac("sha256", str(senha).encode(), salt.encode(), int(iteracoes))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(derivado.hex(), esperado)


class Usuario(EntidadeBase):
    """Classe abstrata de usuário do sistema."""

    perfil = None  # sobrescrito nas subclasses

    def __init__(self, nome, email, senha=None, senha_hash=None, ativo=True, id=None):
        super().__init__(id)
        self.nome = nome
        self.email = email
        if senha_hash is not None:
            self._senha_hash = senha_hash
        else:
            self.definir_senha(senha)
        self._ativo = bool(ativo)

    @property
    def nome(self):
        return self._nome

    @nome.setter
    def nome(self, valor):
        self._nome = texto_obrigatorio(valor, "nome")

    @property
    def email(self):
        return self._email

    @email.setter
    def email(self, valor):
        self._email = validar_email(valor, obrigatorio=True)

    @property
    def ativo(self):
        return self._ativo

    def inativar(self):
        self._ativo = False

    def reativar(self):
        self._ativo = True

    # --- senha: nunca armazenada em texto puro ------------------------------
    def definir_senha(self, senha):
        self._senha_hash = gerar_hash_senha(senha)

    def verificar_senha(self, senha):
        return conferir_senha(senha, self._senha_hash)

    # --- contrato dos perfis -------------------------------------------------
    @property
    @abstractmethod
    def permissoes(self):
        """Conjunto de permissões (strings) do perfil."""

    @abstractmethod
    def pode_visualizar(self, atendimento):
        """Se o usuário pode ver/alterar o atendimento (RN13)."""

    def pode(self, permissao):
        return permissao in self.permissoes

    # --- métodos especiais ---------------------------------------------------
    def __str__(self):
        return f"{self._nome} <{self._email}> ({self.perfil.value})"

    def __repr__(self):
        return f"{type(self).__name__}(id={self._id!r}, email={self._email!r})"

    def to_dict(self):
        return {
            "id": self._id,
            "perfil": self.perfil.value,
            "nome": self._nome,
            "email": self._email,
            "senha_hash": self._senha_hash,
            "ativo": self._ativo,
        }

    @classmethod
    def from_dict(cls, dados):
        return cls(
            dados["nome"], dados["email"], senha_hash=dados["senha_hash"],
            ativo=dados.get("ativo", True), id=dados.get("id"),
        )


class Profissional(Usuario):
    perfil = Perfil.PROFISSIONAL

    @property
    def permissoes(self):
        return frozenset({"cadastros", "agenda", "atendimentos", "historico", "catalogo"})

    def pode_visualizar(self, atendimento):
        return True


class Administrador(Profissional):
    perfil = Perfil.ADMINISTRADOR

    @property
    def permissoes(self):
        return super().permissoes | {"usuarios", "permissoes", "configuracoes"}


class Colaborador(Usuario):
    perfil = Perfil.COLABORADOR

    @property
    def permissoes(self):
        return frozenset({"atendimentos", "historico"})

    def pode_visualizar(self, atendimento):
        return atendimento.usuario_id == self.id


CLASSES_POR_PERFIL = {
    Perfil.PROFISSIONAL: Profissional,
    Perfil.COLABORADOR: Colaborador,
    Perfil.ADMINISTRADOR: Administrador,
}


def usuario_from_dict(dados):
    """Fábrica: reconstrói a subclasse correta a partir do campo ``perfil``."""
    try:
        classe = CLASSES_POR_PERFIL[Perfil(dados["perfil"])]
    except (KeyError, ValueError):
        raise ValidacaoError(f"Perfil de usuário inválido: {dados.get('perfil')!r}.") from None
    return classe.from_dict(dados)
