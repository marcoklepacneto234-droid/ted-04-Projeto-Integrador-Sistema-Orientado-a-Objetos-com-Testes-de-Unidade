"""Abstração base das entidades persistíveis."""

from abc import ABC, abstractmethod

from ..exceptions import ValidacaoError


class EntidadeBase(ABC):
    """Contrato comum de toda entidade do domínio.

    Fornece identificador, igualdade por identidade de negócio (``__eq__``) e
    obriga as subclasses a implementar a serialização (``to_dict``/``from_dict``),
    usada pela camada de persistência.
    """

    def __init__(self, id=None):
        self._id = id

    @property
    def id(self):
        return self._id

    @id.setter
    def id(self, valor):
        if self._id is not None and valor != self._id:
            raise ValidacaoError("O identificador de uma entidade não pode ser alterado.")
        self._id = valor

    @abstractmethod
    def to_dict(self):
        """Representação serializável (JSON) da entidade."""

    @classmethod
    @abstractmethod
    def from_dict(cls, dados):
        """Reconstrói a entidade a partir de :meth:`to_dict`."""

    def __eq__(self, other):
        if not isinstance(other, EntidadeBase) or type(self) is not type(other):
            return NotImplemented
        if self._id is None or other._id is None:
            return self is other
        return self._id == other._id

    def __hash__(self):
        return hash((type(self).__name__, self._id if self._id is not None else id(self)))
