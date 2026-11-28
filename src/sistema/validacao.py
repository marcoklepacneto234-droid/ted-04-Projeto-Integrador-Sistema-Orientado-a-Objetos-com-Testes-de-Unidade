"""Funções utilitárias de validação e normalização de dados."""

import re
import unicodedata

from .exceptions import ValidacaoError

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def texto_obrigatorio(valor, campo):
    """Retorna o texto sem espaços nas pontas ou levanta ValidacaoError se vazio."""
    if valor is None or not str(valor).strip():
        raise ValidacaoError(f"O campo '{campo}' é obrigatório.")
    return str(valor).strip()


def normalizar_telefone(valor):
    """Devolve apenas os dígitos (DDD + número). Aceita prefixo 55."""
    digitos = re.sub(r"\D", "", str(valor or ""))
    if not digitos:
        raise ValidacaoError("O campo 'telefone' é obrigatório.")
    if len(digitos) in (12, 13) and digitos.startswith("55"):
        digitos = digitos[2:]
    if len(digitos) not in (10, 11):
        raise ValidacaoError("Telefone inválido: informe DDD + número (10 ou 11 dígitos).")
    return digitos


def formatar_telefone(digitos):
    """Formata '99999999999' como '(99) 99999-9999'."""
    if len(digitos) == 11:
        return f"({digitos[:2]}) {digitos[2:7]}-{digitos[7:]}"
    return f"({digitos[:2]}) {digitos[2:6]}-{digitos[6:]}"


def validar_email(valor, obrigatorio=False):
    """Valida e normaliza (minúsculas) um e-mail. Vazio é aceito se não obrigatório."""
    if valor is None or not str(valor).strip():
        if obrigatorio:
            raise ValidacaoError("O campo 'e-mail' é obrigatório.")
        return None
    email = str(valor).strip().lower()
    if not _EMAIL.match(email):
        raise ValidacaoError(f"E-mail inválido: {valor!r}.")
    return email


def validar_duracao(minutos):
    """Duração em minutos: inteiro positivo de até 24h."""
    if isinstance(minutos, bool) or not isinstance(minutos, int):
        raise ValidacaoError("A duração deve ser um número inteiro de minutos.")
    if minutos <= 0 or minutos > 24 * 60:
        raise ValidacaoError("A duração deve estar entre 1 minuto e 24 horas.")
    return minutos


def normalizar_texto(valor):
    """Minúsculas e sem acentos, para buscas parciais (RF12)."""
    decomposto = unicodedata.normalize("NFD", str(valor or ""))
    sem_acento = "".join(c for c in decomposto if unicodedata.category(c) != "Mn")
    return sem_acento.lower().strip()
