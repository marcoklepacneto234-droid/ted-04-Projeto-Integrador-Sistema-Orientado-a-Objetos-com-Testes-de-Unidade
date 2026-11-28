"""Fixtures compartilhadas pelos testes (unittest)."""

import unittest
from datetime import datetime

from sistema.models import Colaborador, Profissional
from sistema.persistence import Armazenamento, RepositorioMemoria
from sistema.services import (
    AgendaService,
    AuthService,
    CatalogoService,
    ClienteService,
    EnviadorEmailMemoria,
)

DIA = datetime(2026, 12, 1)  # terça-feira


def hora(h, m=0, dia=DIA):
    return dia.replace(hour=h, minute=m)


class BaseSistema(unittest.TestCase):
    """Monta um sistema completo em memória com admin, colaborador e catálogo inicial."""

    def setUp(self):
        self.db = Armazenamento(RepositorioMemoria())
        self.db.carregar()
        self.email = EnviadorEmailMemoria()
        self.auth = AuthService(self.db, self.email)
        self.catalogo = CatalogoService(self.db)
        self.clientes = ClienteService(self.db)
        self.agenda = AgendaService(self.db)
        self.admin = self.auth.criar_usuario_inicial("José Henrique", "jose@jh.com", "senha123")
        self.colab = self.auth.cadastrar_usuario(self.admin, "Carlos", "carlos@jh.com", "senha456")
        self.catalogo.carregar_tipos_iniciais()
        self.limpeza = next(t for t in self.catalogo.listar(self.admin) if t.nome == "Limpeza")
        self.reparo = next(t for t in self.catalogo.listar(self.admin) if t.nome == "Reparo")
        self.cliente, _ = self.clientes.cadastrar_cliente(self.admin, "Ana Souza", "(89) 99999-1234")
        self.end1 = self.clientes.adicionar_endereco(
            self.admin, self.cliente.id, "Rua das Flores", "10", "Centro", "Balsas", "MA")
        self.end2 = self.clientes.adicionar_endereco(
            self.admin, self.cliente.id, "Av. Brasil", "500", "Bairro Novo", "Balsas", "MA")
        self.equip = self.clientes.adicionar_equipamento(
            self.admin, self.cliente.id, self.end1.id, "Split", "LG", "Dual Inverter", "12000 BTU")

    def agendar(self, h, m=0, tipo=None, endereco=None, duracao=None, usuario_id=None, dia=DIA):
        tipo = tipo or self.limpeza
        endereco = endereco or self.end1
        return self.agenda.criar_agendamento(
            self.admin, self.cliente.id, endereco.id, tipo.id, hora(h, m, dia),
            duracao_min=duracao, usuario_id=usuario_id).atendimento
