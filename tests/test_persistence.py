"""Testes de persistência: JSON em disco, memória, ida e volta e erros."""

import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from sistema.exceptions import PersistenciaError
from sistema.models import Administrador, Cliente, StatusAtendimento
from sistema.persistence import (
    Armazenamento,
    Repositorio,
    RepositorioJSON,
    RepositorioMemoria,
)
from sistema.services import (
    AgendaService,
    AuthService,
    CatalogoService,
    ClienteService,
)

from .helpers import hora


class TestRepositorios(unittest.TestCase):
    def test_repositorio_e_abstrato(self):
        with self.assertRaises(TypeError):
            Repositorio()

    def test_armazenamento_exige_repositorio(self):
        with self.assertRaises(TypeError):
            Armazenamento("arquivo.json")

    def test_json_inexistente_retorna_vazio(self):
        with tempfile.TemporaryDirectory() as pasta:
            self.assertEqual(RepositorioJSON(Path(pasta) / "nao_existe.json").carregar(), {})

    def test_json_salva_e_carrega_acentos(self):
        with tempfile.TemporaryDirectory() as pasta:
            repo = RepositorioJSON(Path(pasta) / "sub" / "dados.json")  # cria a pasta
            repo.salvar({"nome": "José Antônio"})
            self.assertIn("José Antônio", repo.caminho.read_text(encoding="utf-8"))
            self.assertEqual(repo.carregar(), {"nome": "José Antônio"})

    def test_json_corrompido_gera_erro_de_dominio(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            caminho.write_text("{ isto não é json", encoding="utf-8")
            with self.assertRaises(PersistenciaError):
                RepositorioJSON(caminho).carregar()

    def test_json_formato_inesperado(self):
        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "dados.json"
            caminho.write_text("[1, 2]", encoding="utf-8")
            with self.assertRaises(PersistenciaError):
                RepositorioJSON(caminho).carregar()

    def test_json_nao_deixa_temporarios(self):
        with tempfile.TemporaryDirectory() as pasta:
            repo = RepositorioJSON(Path(pasta) / "dados.json")
            repo.salvar({"a": 1})
            repo.salvar({"a": 2})
            self.assertEqual([p.name for p in Path(pasta).iterdir()], ["dados.json"])

    def test_json_destino_invalido(self):
        with tempfile.TemporaryDirectory() as pasta:
            arquivo = Path(pasta) / "arquivo"
            arquivo.write_text("x")
            with self.assertRaises(PersistenciaError):
                RepositorioJSON(arquivo / "dados.json").salvar({})

    def test_memoria_isola_copias(self):
        repo = RepositorioMemoria()
        dados = {"lista": [1]}
        repo.salvar(dados)
        dados["lista"].append(2)
        self.assertEqual(repo.carregar(), {"lista": [1]})


class TestPersistenciaDoSistema(unittest.TestCase):
    def setUp(self):
        self._pasta = tempfile.TemporaryDirectory()
        self.addCleanup(self._pasta.cleanup)
        self.caminho = Path(self._pasta.name) / "sistema.json"

    def _abrir(self):
        db = Armazenamento(RepositorioJSON(self.caminho))
        db.carregar()
        return db, AuthService(db), CatalogoService(db), ClienteService(db), AgendaService(db)

    def _popular(self):
        db, auth, catalogo, clientes, agenda = self._abrir()
        admin = auth.criar_usuario_inicial("José", "jose@jh.com", "senha123")
        colab = auth.cadastrar_usuario(admin, "Carlos", "carlos@jh.com", "senha456")
        catalogo.carregar_tipos_iniciais()
        tipo = next(iter(db.tipos_servico.values()))
        cliente, _ = clientes.cadastrar_cliente(admin, "Ana", "(89) 99999-1234", "ana@x.com")
        end = clientes.adicionar_endereco(admin, cliente.id, "Rua A", "10", "Centro", "Balsas", "MA", "65800-000")
        eq = clientes.adicionar_equipamento(admin, cliente.id, end.id, "Split", "LG", "X", "12000 BTU")
        a = agenda.criar_agendamento(admin, cliente.id, end.id, tipo.id, hora(9),
                                     equipamento_id=eq.id, usuario_id=colab.id).atendimento
        agenda.atualizar_status(colab, a.id, "Em andamento", agora=datetime(2026, 12, 1, 9, 5))
        agenda.registrar_tecnico(colab, a.id, "Filtro sujo", "Limpeza", ["Filtro"], "ok",
                                 agora=datetime(2026, 12, 1, 9, 50))
        return cliente.id, a.id

    def test_dados_sobrevivem_ao_reinicio(self):
        cliente_id, atendimento_id = self._popular()
        db, *_ = self._abrir()  # "reabre" a aplicação
        self.assertEqual(len(db.usuarios), 2)
        self.assertEqual(len(db.tipos_servico), 5)
        cliente = db.obter_cliente(cliente_id)
        self.assertEqual(cliente.nome, "Ana")
        self.assertEqual(cliente.enderecos[0].cep, "65800000")
        self.assertEqual(cliente.equipamentos[0].cliente_id, cliente_id)
        a = db.obter_atendimento(atendimento_id)
        self.assertEqual(a.status, StatusAtendimento.EM_ANDAMENTO)
        self.assertEqual(a.registros[0].pecas, ("Filtro",))
        self.assertEqual(a.alteracoes[0].data_hora, datetime(2026, 12, 1, 9, 5))

    def test_senha_persistida_como_hash_e_login_funciona_apos_reinicio(self):
        self._popular()
        texto = self.caminho.read_text(encoding="utf-8")
        self.assertNotIn("senha123", texto)
        self.assertNotIn("senha456", texto)
        _, auth, *_ = self._abrir()
        self.assertEqual(auth.autenticar("jose@jh.com", "senha123").usuario.nome, "José")

    def test_subclasses_de_usuario_restauradas(self):
        self._popular()
        db, *_ = self._abrir()
        tipos = sorted(type(u).__name__ for u in db.usuarios.values())
        self.assertEqual(tipos, ["Administrador", "Colaborador"])

    def test_contadores_continuam_apos_reinicio(self):
        cliente_id, _ = self._popular()
        _, auth, _, clientes, _ = self._abrir()
        admin = auth.autenticar("jose@jh.com", "senha123").usuario
        novo, _ = clientes.cadastrar_cliente(admin, "Bruno", "89 98888-0000")
        self.assertGreater(novo.id, cliente_id)
        novo_end = clientes.adicionar_endereco(admin, novo.id, "Rua B", "1", "Centro", "Balsas", "MA")
        self.assertEqual(novo_end.id, 2)  # o endereço 1 já pertence à Ana

    def test_exclusao_e_edicao_sao_persistidas(self):
        cliente_id, _ = self._popular()
        _, auth, _, clientes, _ = self._abrir()
        admin = auth.autenticar("jose@jh.com", "senha123").usuario
        temp, _ = clientes.cadastrar_cliente(admin, "Temp", "89 97777-0000")
        clientes.excluir_cliente(admin, temp.id)
        clientes.editar_cliente(admin, cliente_id, nome="Ana Maria")
        db, *_ = self._abrir()
        self.assertNotIn(temp.id, db.clientes)
        self.assertEqual(db.obter_cliente(cliente_id).nome, "Ana Maria")

    def test_arquivo_json_e_legivel_e_estruturado(self):
        self._popular()
        dados = json.loads(self.caminho.read_text(encoding="utf-8"))
        for chave in ("versao", "config", "contadores", "usuarios", "clientes",
                      "tipos_servico", "atendimentos"):
            self.assertIn(chave, dados)
        self.assertEqual(dados["config"]["tempo_deslocamento_min"], 30)

    def test_configuracao_persistida(self):
        db, *_ = self._abrir()
        db.config["tempo_deslocamento_min"] = 45
        db.salvar()
        db2, *_ = self._abrir()
        self.assertEqual(db2.config["tempo_deslocamento_min"], 45)
        self.assertEqual(db2.config["timeout_sessao_min"], 30)  # padrão preservado

    def test_carga_inicial_nao_duplica_apos_reinicio(self):
        self._popular()
        _, _, catalogo, _, _ = self._abrir()
        self.assertEqual(catalogo.carregar_tipos_iniciais(), [])

    def test_repositorio_em_memoria_e_intercambiavel(self):
        db = Armazenamento(RepositorioMemoria())
        db.carregar()
        auth = AuthService(db)
        auth.criar_usuario_inicial("José", "jose@jh.com", "senha123")
        db2 = Armazenamento(db._repo)
        db2.carregar()
        self.assertEqual(len(db2.usuarios), 1)

    def test_arquivo_corrompido_impede_carga(self):
        self.caminho.write_text("{quebrado", encoding="utf-8")
        with self.assertRaises(PersistenciaError):
            Armazenamento(RepositorioJSON(self.caminho)).carregar()
