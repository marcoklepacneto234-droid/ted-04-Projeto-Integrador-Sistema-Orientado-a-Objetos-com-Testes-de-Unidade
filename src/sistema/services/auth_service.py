"""Autenticação, sessão, recuperação de senha e gestão de colaboradores (RF13, RF17, RF18)."""

import secrets
from datetime import datetime, timedelta

from ..exceptions import (
    AutenticacaoError,
    NaoEncontradoError,
    PermissaoNegadaError,
    SessaoExpiradaError,
    ValidacaoError,
)
from ..models import Administrador, Colaborador, Perfil, Profissional
from ..validacao import validar_email
from .notificacao import EnviadorEmail, EnviadorEmailMemoria
from .permissoes import exigir

_PERFIS_CRIAVEIS = {Perfil.COLABORADOR: Colaborador, Perfil.PROFISSIONAL: Profissional,
                    Perfil.ADMINISTRADOR: Administrador}


class Sessao:
    """Sessão autenticada que expira por inatividade (RF13)."""

    def __init__(self, usuario, inicio, timeout_min=30):
        self._usuario = usuario
        self._ultimo_acesso = inicio
        self._timeout = timedelta(minutes=timeout_min)

    @property
    def usuario(self):
        return self._usuario

    @property
    def ultimo_acesso(self):
        return self._ultimo_acesso

    def expirada(self, agora=None):
        return (agora or datetime.now()) - self._ultimo_acesso > self._timeout

    def renovar(self, agora=None):
        self._ultimo_acesso = agora or datetime.now()

    def __repr__(self):
        return f"Sessao({self._usuario.email!r}, ultimo_acesso={self._ultimo_acesso:%H:%M:%S})"


class AuthService:
    def __init__(self, db, enviador=None, validade_token_min=30):
        if enviador is not None and not isinstance(enviador, EnviadorEmail):
            raise TypeError("enviador deve ser um EnviadorEmail.")
        self._db = db
        self._enviador = enviador or EnviadorEmailMemoria()
        self._validade_token = timedelta(minutes=validade_token_min)
        self._tokens = {}  # token -> (usuario_id, expira_em)

    def _por_email(self, email):
        email = (email or "").strip().lower()
        return next((u for u in self._db.usuarios.values() if u.email == email), None)

    # --- RF13 ----------------------------------------------------------------
    def autenticar(self, email, senha, agora=None):
        usuario = self._por_email(email)
        # mesma mensagem para e-mail inexistente e senha errada (não revela cadastro)
        if usuario is None or not usuario.verificar_senha(senha):
            raise AutenticacaoError("E-mail ou senha inválidos.")
        if not usuario.ativo:
            raise AutenticacaoError("Usuário inativo.")
        return Sessao(usuario, agora or datetime.now(), self._db.config["timeout_sessao_min"])

    def validar_sessao(self, sessao, agora=None):
        agora = agora or datetime.now()
        if sessao.expirada(agora):
            raise SessaoExpiradaError("Sessão expirada por inatividade. Entre novamente.")
        if not sessao.usuario.ativo:
            raise AutenticacaoError("Usuário inativo.")
        sessao.renovar(agora)
        return sessao.usuario

    # --- RF18 ----------------------------------------------------------------
    def solicitar_recuperacao_senha(self, email, agora=None):
        """Envia instruções por e-mail. Não revela se o e-mail existe."""
        usuario = self._por_email(email)
        if usuario is None or not usuario.ativo:
            return None
        token = secrets.token_urlsafe(24)
        expira = (agora or datetime.now()) + self._validade_token
        self._tokens[token] = (usuario.id, expira)
        self._enviador.enviar(
            usuario.email, "Recuperação de senha - JH Refrigeração",
            f"Use o código abaixo para redefinir sua senha (válido por "
            f"{int(self._validade_token.total_seconds() // 60)} minutos):\n{token}",
        )
        return token

    def redefinir_senha(self, token, nova_senha, agora=None):
        registro = self._tokens.get(token)
        if registro is None:
            raise AutenticacaoError("Código de recuperação inválido.")
        usuario_id, expira = registro
        if (agora or datetime.now()) > expira:
            del self._tokens[token]
            raise AutenticacaoError("Código de recuperação expirado.")
        usuario = self._db.obter_usuario(usuario_id)
        usuario.definir_senha(nova_senha)  # valida o tamanho antes de consumir o token
        del self._tokens[token]
        self._db.salvar()

    # --- RF17 ----------------------------------------------------------------
    def criar_usuario_inicial(self, nome, email, senha):
        """Cria o primeiro administrador (carga inicial). Só funciona sem usuários."""
        if self._db.usuarios:
            raise PermissaoNegadaError("Já existem usuários cadastrados.")
        admin = Administrador(nome, email, senha)
        admin.id = self._db.proximo_id("usuarios")
        self._db.usuarios[admin.id] = admin
        self._db.salvar()
        return admin

    def cadastrar_usuario(self, ator, nome, email, senha, perfil=Perfil.COLABORADOR):
        exigir(ator, "usuarios")
        perfil = perfil if isinstance(perfil, Perfil) else Perfil(perfil)
        email = validar_email(email, obrigatorio=True)
        if self._por_email(email):
            raise ValidacaoError("Já existe um usuário com este e-mail.")
        usuario = _PERFIS_CRIAVEIS[perfil](nome, email, senha)
        usuario.id = self._db.proximo_id("usuarios")
        self._db.usuarios[usuario.id] = usuario
        self._db.salvar()
        return usuario

    def inativar_usuario(self, ator, usuario_id):
        exigir(ator, "usuarios")
        if ator.id == usuario_id:
            raise ValidacaoError("Você não pode inativar o seu próprio usuário.")
        self._db.obter_usuario(usuario_id).inativar()
        self._db.salvar()

    def reativar_usuario(self, ator, usuario_id):
        exigir(ator, "usuarios")
        self._db.obter_usuario(usuario_id).reativar()
        self._db.salvar()

    def listar_usuarios(self, ator):
        exigir(ator, "usuarios")
        return sorted(self._db.usuarios.values(), key=lambda u: u.nome.lower())
