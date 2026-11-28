"""Camada de serviços (regras de negócio e casos de uso)."""

from .agenda_service import AgendaService, ResultadoAgendamento, TelaInicial
from .auth_service import AuthService, Sessao
from .catalogo_service import CatalogoService
from .cliente_service import ClienteService, ResultadoBusca
from .notificacao import EnviadorEmail, EnviadorEmailConsole, EnviadorEmailMemoria
from .permissoes import exigir

__all__ = [
    "AgendaService", "AuthService", "CatalogoService", "ClienteService", "EnviadorEmail",
    "EnviadorEmailConsole", "EnviadorEmailMemoria", "ResultadoAgendamento", "ResultadoBusca",
    "Sessao", "TelaInicial", "exigir",
]
