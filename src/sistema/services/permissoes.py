"""Verificação de permissões por perfil (RN13)."""

from ..exceptions import PermissaoNegadaError


def exigir(ator, permissao):
    """Levanta PermissaoNegadaError se ``ator`` não tiver a permissão."""
    if ator is None or not ator.ativo or not ator.pode(permissao):
        raise PermissaoNegadaError(
            f"Acesso negado: a operação exige a permissão '{permissao}'."
        )
