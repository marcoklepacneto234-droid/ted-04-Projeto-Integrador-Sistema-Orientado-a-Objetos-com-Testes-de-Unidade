"""Testes da interface de linha de comando com entradas simuladas."""

import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path

from sistema.cli import Aplicacao, ler_data, ler_data_hora
from sistema.persistence import Armazenamento, RepositorioJSON
from sistema.services import AuthService, CatalogoService


class TestParsers(unittest.TestCase):
    def test_ler_data(self):
        self.assertEqual(ler_data("01/12/2026"), date(2026, 12, 1))
        self.assertEqual(ler_data(""), date.today())

    def test_ler_data_hora(self):
        self.assertEqual(ler_data_hora("01/12/2026 09:30"), datetime(2026, 12, 1, 9, 30))

    def test_formato_invalido(self):
        with self.assertRaises(ValueError):
            ler_data("2026-12-01")


class TestAplicacao(unittest.TestCase):
    def setUp(self):
        self._pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self._pasta.cleanup)
        self.caminho = Path(self._pasta.name) / "sistema.json"
        db = Armazenamento(RepositorioJSON(self.caminho))
        db.carregar()
        AuthService(db).criar_usuario_inicial("José", "jose@jh.com", "senha123")
        CatalogoService(db).carregar_tipos_iniciais()
        self.saida = []

    def _app(self, entradas, senha="senha123"):
        it = iter(entradas)
        return Aplicacao(self.caminho, entrada=lambda _: next(it), saida=self.saida.append,
                         senha=lambda _: senha)

    def test_sem_usuarios_orienta_a_rodar_seed(self):
        vazio = Path(self._pasta.name) / "vazio.json"
        app = Aplicacao(vazio, entrada=lambda _: "", saida=self.saida.append)
        self.assertEqual(app.executar(), 1)
        self.assertIn("seed.py", self.saida[0])

    def test_login_invalido_tres_vezes_encerra(self):
        app = self._app(["jose@jh.com"] * 3, senha="errada")
        self.assertEqual(app.executar(), 1)
        self.assertEqual(sum("inválidos" in linha for linha in self.saida), 3)

    def test_fluxo_cadastrar_cliente_e_sair(self):
        entradas = ["jose@jh.com",
                    "5", "Ana Souza", "(89) 99999-1234", "", "n", "s",
                    "Rua A", "10", "Centro", "Balsas", "MA",
                    "4", "souza", "0"]
        self.assertEqual(self._app(entradas).executar(), 0)
        texto = "\n".join(self.saida)
        self.assertIn("Cliente cadastrado: Ana Souza", texto)
        self.assertIn("Endereço cadastrado", texto)
        self.assertIn("(89) 99999-1234", texto)

    def test_erro_de_dominio_nao_derruba_o_menu(self):
        entradas = ["jose@jh.com", "5", "", "123", "", "n", "n", "0"]
        self.assertEqual(self._app(entradas).executar(), 0)
        self.assertTrue(any(l.startswith("Erro:") for l in self.saida))

    def test_entrada_invalida_nao_derruba_o_menu(self):
        entradas = ["jose@jh.com", "6", "abc", "0"]
        self.assertEqual(self._app(entradas).executar(), 0)
        self.assertTrue(any("Entrada inválida" in l for l in self.saida))

    def test_opcao_inexistente(self):
        self.assertEqual(self._app(["jose@jh.com", "99", "0"]).executar(), 0)
        self.assertIn("Opção inválida.", self.saida)
