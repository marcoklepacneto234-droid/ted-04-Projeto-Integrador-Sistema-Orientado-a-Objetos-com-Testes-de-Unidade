"""Exceções de domínio do sistema.

Todas herdam de :class:`ErroDeDominio`, o que permite tratar qualquer falha
esperada de regra de negócio com um único ``except``.
"""


class ErroDeDominio(Exception):
    """Base de todas as falhas esperadas de regra de negócio."""


class ValidacaoError(ErroDeDominio):
    """Dado inválido ou campo obrigatório ausente (RN01, RN03, RN12...)."""


class NaoEncontradoError(ErroDeDominio):
    """Registro inexistente."""


class RegistroEmUsoError(ErroDeDominio):
    """Registro com histórico não pode ser excluído, apenas inativado (RN10)."""


class TransicaoInvalidaError(ErroDeDominio):
    """Mudança de status não permitida (RN06)."""


class ConflitoHorarioError(ErroDeDominio):
    """Agendamento sobreposto para o mesmo profissional (RN04)."""

    def __init__(self, mensagem, conflitante=None, sugestao=None):
        super().__init__(mensagem)
        self.conflitante = conflitante
        self.sugestao = sugestao


class PermissaoNegadaError(ErroDeDominio):
    """Usuário sem permissão para a operação (RN13)."""


class AutenticacaoError(ErroDeDominio):
    """Credenciais inválidas ou usuário inativo (RF13)."""


class SessaoExpiradaError(AutenticacaoError):
    """Sessão encerrada por inatividade (RF13)."""


class PersistenciaError(ErroDeDominio):
    """Falha ao ler ou gravar os dados persistidos."""
