"""Repositórios: abstração de onde os dados são gravados (JSON em disco ou memória)."""

import copy
import json
import os
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path

from ..exceptions import PersistenciaError


class Repositorio(ABC):
    """Contrato de persistência: grava e recupera o documento completo do sistema."""

    @abstractmethod
    def carregar(self):
        """Devolve o dicionário salvo ou ``{}`` se ainda não houver dados."""

    @abstractmethod
    def salvar(self, dados):
        """Grava o dicionário completo."""


class RepositorioJSON(Repositorio):
    """Persiste em um arquivo JSON, com gravação atômica (arquivo temporário + rename)."""

    def __init__(self, caminho):
        self._caminho = Path(caminho)

    @property
    def caminho(self):
        return self._caminho

    def carregar(self):
        if not self._caminho.exists():
            return {}
        try:
            with open(self._caminho, encoding="utf-8") as arquivo:
                dados = json.load(arquivo)
        except json.JSONDecodeError as erro:
            raise PersistenciaError(f"Arquivo de dados corrompido ({self._caminho}): {erro}") from erro
        except OSError as erro:
            raise PersistenciaError(f"Não foi possível ler {self._caminho}: {erro}") from erro
        if not isinstance(dados, dict):
            raise PersistenciaError(f"Formato inesperado em {self._caminho}.")
        return dados

    def salvar(self, dados):
        try:
            self._caminho.parent.mkdir(parents=True, exist_ok=True)
            descritor, temporario = tempfile.mkstemp(
                dir=self._caminho.parent, prefix=".tmp-", suffix=".json"
            )
            with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False, indent=2)
            os.replace(temporario, self._caminho)
        except OSError as erro:
            raise PersistenciaError(f"Não foi possível gravar {self._caminho}: {erro}") from erro

    def __repr__(self):
        return f"RepositorioJSON({str(self._caminho)!r})"


class RepositorioMemoria(Repositorio):
    """Mantém o documento em memória (útil para testes e demonstrações)."""

    def __init__(self, dados=None):
        self._dados = copy.deepcopy(dados) if dados else {}

    def carregar(self):
        return copy.deepcopy(self._dados)

    def salvar(self, dados):
        self._dados = copy.deepcopy(dados)
