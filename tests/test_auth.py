"""Testes de autenticação, sessão, recuperação de senha e gestão de usuários (RF13, RF17, RF18)."""

import unittest
from datetime import datetime, timedelta

from sistema.exceptions import (
    AutenticacaoError,
    PermissaoNegadaError,
    SessaoExpiradaError,
    ValidacaoError,
)
from sistema.models import Administrador, Colaborador, Perfil, Profissional
from sistema.services import EnviadorEmail, EnviadorEmailMemoria

from .helpers import BaseSistema

AGORA = datetime(2026, 12, 1, 9, 0)


class TestAutenticacao(BaseSistema):
    def test_login_valido(self):
        sessao = self.auth.autenticar("jose@jh.com", "senha123", AGORA)
        self.assertEqual(sessao.usuario, self.admin)

    def test_email_nao_diferencia_caixa(self):
        self.assertEqual(self.auth.autenticar(" JOSE@JH.COM ", "senha123").usuario, self.admin)

    def test_credenciais_invalidas_impedem_acesso(self):
        with self.assertRaises(AutenticacaoError):
            self.auth.autenticar("jose@jh.com", "errada")
        with self.assertRaises(AutenticacaoError):
            self.auth.autenticar("naoexiste@jh.com", "senha123")

    def test_mensagem_igual_para_email_e_senha_errados(self):
        with self.assertRaises(AutenticacaoError) as e1:
            self.auth.autenticar("jose@jh.com", "errada")
        with self.assertRaises(AutenticacaoError) as e2:
            self.auth.autenticar("naoexiste@jh.com", "x")
        self.assertEqual(str(e1.exception), str(e2.exception))

    def test_usuario_inativo_nao_entra(self):
        self.auth.inativar_usuario(self.admin, self.colab.id)
        with self.assertRaises(AutenticacaoError):
            self.auth.autenticar("carlos@jh.com", "senha456")

    def test_sessao_expira_por_inatividade(self):
        sessao = self.auth.autenticar("jose@jh.com", "senha123", AGORA)
        self.auth.validar_sessao(sessao, AGORA + timedelta(minutes=29))
        with self.assertRaises(SessaoExpiradaError):
            self.auth.validar_sessao(sessao, AGORA + timedelta(minutes=29) + timedelta(minutes=31))

    def test_atividade_renova_a_sessao(self):
        sessao = self.auth.autenticar("jose@jh.com", "senha123", AGORA)
        self.auth.validar_sessao(sessao, AGORA + timedelta(minutes=20))
        self.auth.validar_sessao(sessao, AGORA + timedelta(minutes=45))  # 25 min após a renovação

    def test_timeout_configuravel(self):
        self.db.config["timeout_sessao_min"] = 5
        sessao = self.auth.autenticar("jose@jh.com", "senha123", AGORA)
        with self.assertRaises(SessaoExpiradaError):
            self.auth.validar_sessao(sessao, AGORA + timedelta(minutes=6))

    def test_sessao_de_usuario_inativado_e_recusada(self):
        sessao = self.auth.autenticar("carlos@jh.com", "senha456", AGORA)
        self.auth.inativar_usuario(self.admin, self.colab.id)
        with self.assertRaises(AutenticacaoError):
            self.auth.validar_sessao(sessao, AGORA)


class TestRecuperacaoSenha(BaseSistema):
    def test_rf18_envia_instrucoes_para_email_cadastrado(self):
        token = self.auth.solicitar_recuperacao_senha("carlos@jh.com", AGORA)
        self.assertEqual(len(self.email.enviados), 1)
        self.assertEqual(self.email.enviados[0]["para"], "carlos@jh.com")
        self.assertIn(token, self.email.enviados[0]["corpo"])

    def test_rf18_nao_revela_email_inexistente(self):
        self.assertIsNone(self.auth.solicitar_recuperacao_senha("fantasma@x.com"))
        self.assertEqual(self.email.enviados, [])

    def test_rf18_redefinicao_com_token_valido(self):
        token = self.auth.solicitar_recuperacao_senha("carlos@jh.com", AGORA)
        self.auth.redefinir_senha(token, "novaSenha1", AGORA + timedelta(minutes=5))
        self.auth.autenticar("carlos@jh.com", "novaSenha1")
        with self.assertRaises(AutenticacaoError):
            self.auth.autenticar("carlos@jh.com", "senha456")

    def test_rf18_token_so_pode_ser_usado_uma_vez(self):
        token = self.auth.solicitar_recuperacao_senha("carlos@jh.com", AGORA)
        self.auth.redefinir_senha(token, "novaSenha1", AGORA)
        with self.assertRaises(AutenticacaoError):
            self.auth.redefinir_senha(token, "outraSenha", AGORA)

    def test_rf18_token_expira(self):
        token = self.auth.solicitar_recuperacao_senha("carlos@jh.com", AGORA)
        with self.assertRaises(AutenticacaoError):
            self.auth.redefinir_senha(token, "novaSenha1", AGORA + timedelta(minutes=31))

    def test_rf18_token_invalido(self):
        with self.assertRaises(AutenticacaoError):
            self.auth.redefinir_senha("lixo", "novaSenha1")

    def test_rf18_senha_curta_nao_consome_token(self):
        token = self.auth.solicitar_recuperacao_senha("carlos@jh.com", AGORA)
        with self.assertRaises(ValidacaoError):
            self.auth.redefinir_senha(token, "123", AGORA)
        self.auth.redefinir_senha(token, "senhaOk123", AGORA)

    def test_enviador_e_abstrato_e_validado(self):
        with self.assertRaises(TypeError):
            EnviadorEmail()
        with self.assertRaises(TypeError):
            type(self.auth)(self.db, enviador="smtp")
        self.assertIsInstance(self.email, EnviadorEmailMemoria)


class TestGestaoUsuarios(BaseSistema):
    def test_rf17_admin_cadastra_colaborador(self):
        u = self.auth.cadastrar_usuario(self.admin, "Maria", "maria@jh.com", "abcdef")
        self.assertIsInstance(u, Colaborador)

    def test_rf17_admin_pode_cadastrar_outros_perfis(self):
        self.assertIsInstance(self.auth.cadastrar_usuario(self.admin, "P", "p@jh.com", "abcdef", Perfil.PROFISSIONAL), Profissional)
        self.assertIsInstance(self.auth.cadastrar_usuario(self.admin, "A", "a@jh.com", "abcdef", "administrador"), Administrador)

    def test_rf17_email_duplicado(self):
        with self.assertRaises(ValidacaoError):
            self.auth.cadastrar_usuario(self.admin, "Outro", "CARLOS@jh.com", "abcdef")

    def test_rf17_colaborador_nao_gerencia_usuarios(self):
        with self.assertRaises(PermissaoNegadaError):
            self.auth.cadastrar_usuario(self.colab, "X", "x@jh.com", "abcdef")
        with self.assertRaises(PermissaoNegadaError):
            self.auth.inativar_usuario(self.colab, self.admin.id)
        with self.assertRaises(PermissaoNegadaError):
            self.auth.listar_usuarios(self.colab)

    def test_rf17_profissional_comum_nao_gerencia_usuarios(self):
        prof = self.auth.cadastrar_usuario(self.admin, "P", "p@jh.com", "abcdef", Perfil.PROFISSIONAL)
        with self.assertRaises(PermissaoNegadaError):
            self.auth.cadastrar_usuario(prof, "X", "x@jh.com", "abcdef")

    def test_rf17_inativar_e_reativar(self):
        self.auth.inativar_usuario(self.admin, self.colab.id)
        self.assertFalse(self.colab.ativo)
        self.auth.reativar_usuario(self.admin, self.colab.id)
        self.assertTrue(self.colab.ativo)

    def test_admin_nao_inativa_a_si_mesmo(self):
        with self.assertRaises(ValidacaoError):
            self.auth.inativar_usuario(self.admin, self.admin.id)

    def test_usuario_inicial_so_sem_usuarios(self):
        with self.assertRaises(PermissaoNegadaError):
            self.auth.criar_usuario_inicial("X", "x@jh.com", "abcdef")

    def test_listar_usuarios_ordenado_por_nome(self):
        nomes = [u.nome for u in self.auth.listar_usuarios(self.admin)]
        self.assertEqual(nomes, sorted(nomes, key=str.lower))
