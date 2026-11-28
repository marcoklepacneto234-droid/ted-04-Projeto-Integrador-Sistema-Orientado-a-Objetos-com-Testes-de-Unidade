"""Testes das entidades: criação, validação, encapsulamento, herança, polimorfismo e dunders."""

import unittest
from datetime import date, datetime

from sistema.exceptions import (
    NaoEncontradoError,
    TransicaoInvalidaError,
    ValidacaoError,
)
from sistema.models import (
    Administrador,
    Agenda,
    Atendimento,
    Cliente,
    Colaborador,
    Endereco,
    EntidadeBase,
    Equipamento,
    ItemServico,
    Perfil,
    Profissional,
    RegistroTecnico,
    StatusAtendimento,
    TipoCliente,
    TipoServico,
    Usuario,
    usuario_from_dict,
)
from sistema.models.usuario import conferir_senha, gerar_hash_senha

from .helpers import hora


def novo_atendimento(h=9, m=0, duracao=60, usuario_id=1, endereco_id=1):
    return Atendimento(1, endereco_id, usuario_id, hora(h, m), duracao,
                       [ItemServico(1, "Limpeza", duracao)])


class TestCliente(unittest.TestCase):
    def test_cria_cliente_valido_e_normaliza_telefone(self):
        c = Cliente("  Ana Souza ", "(89) 99999-1234", "ANA@Mail.com")
        self.assertEqual(c.nome, "Ana Souza")
        self.assertEqual(c.telefone, "89999991234")
        self.assertEqual(c.telefone_formatado, "(89) 99999-1234")
        self.assertEqual(c.email, "ana@mail.com")
        self.assertTrue(c.ativo)
        self.assertEqual(c.tipo, TipoCliente.FISICA)

    def test_rn01_nome_obrigatorio(self):
        with self.assertRaises(ValidacaoError):
            Cliente("   ", "89999991234")

    def test_rn01_telefone_obrigatorio(self):
        with self.assertRaises(ValidacaoError):
            Cliente("Ana", "")

    def test_telefone_invalido(self):
        with self.assertRaises(ValidacaoError):
            Cliente("Ana", "1234")

    def test_telefone_com_prefixo_55(self):
        self.assertEqual(Cliente("Ana", "+55 89 99999-1234").telefone, "89999991234")

    def test_email_invalido(self):
        with self.assertRaises(ValidacaoError):
            Cliente("Ana", "89999991234", "sem-arroba")

    def test_tipo_aceita_texto_e_rejeita_invalido(self):
        self.assertEqual(Cliente("Ana", "89999991234", tipo="juridica").tipo, TipoCliente.JURIDICA)
        with self.assertRaises(ValidacaoError):
            Cliente("Ana", "89999991234", tipo="outro")

    def test_encapsulamento_setter_valida(self):
        c = Cliente("Ana", "89999991234")
        with self.assertRaises(ValidacaoError):
            c.nome = ""
        self.assertEqual(c.nome, "Ana")

    def test_inativar_e_reativar(self):
        c = Cliente("Ana", "89999991234")
        c.inativar()
        self.assertFalse(c.ativo)
        c.reativar()
        self.assertTrue(c.ativo)

    def test_composicao_cliente_possui_varios_enderecos(self):
        c = Cliente("Ana", "89999991234", id=1)
        e1 = c.adicionar_endereco(Endereco("Rua A", "1", "Centro", "Balsas", "ma"))
        e2 = c.adicionar_endereco(Endereco("Rua B", "2", "Centro", "Balsas", "MA"))
        self.assertEqual((e1.id, e2.id), (1, 2))
        self.assertEqual(len(c.enderecos), 2)
        self.assertEqual(c.obter_endereco(2), e2)

    def test_enderecos_expostos_como_tupla_imutavel(self):
        c = Cliente("Ana", "89999991234", id=1)
        c.adicionar_endereco(Endereco("Rua A", "1", "Centro", "Balsas", "MA"))
        self.assertIsInstance(c.enderecos, tuple)

    def test_endereco_de_outro_cliente_nao_encontrado(self):
        c = Cliente("Ana", "89999991234", id=1)
        with self.assertRaises(NaoEncontradoError):
            c.obter_endereco(99)

    def test_rn02_equipamento_exige_endereco_do_proprio_cliente(self):
        c = Cliente("Ana", "89999991234", id=1)
        with self.assertRaises(NaoEncontradoError):
            c.adicionar_equipamento(Equipamento("Split", "LG", "X", endereco_id=7))

    def test_equipamento_recebe_cliente_ao_ser_agregado(self):
        c = Cliente("Ana", "89999991234", id=5)
        end = c.adicionar_endereco(Endereco("Rua A", "1", "Centro", "Balsas", "MA"))
        eq = c.adicionar_equipamento(Equipamento("Split", "LG", "X", end.id))
        self.assertEqual(eq.cliente_id, 5)
        self.assertEqual(c.equipamentos_ativos, (eq,))

    def test_nao_remove_endereco_com_equipamento(self):
        c = Cliente("Ana", "89999991234", id=1)
        end = c.adicionar_endereco(Endereco("Rua A", "1", "Centro", "Balsas", "MA"))
        c.adicionar_equipamento(Equipamento("Split", "LG", "X", end.id))
        with self.assertRaises(ValidacaoError):
            c.remover_endereco(end.id)

    def test_dunder_str_repr(self):
        c = Cliente("Ana", "89999991234", id=3)
        self.assertEqual(str(c), "Ana - (89) 99999-1234")
        self.assertIn("id=3", repr(c))
        c.inativar()
        self.assertIn("[inativo]", str(c))

    def test_dunder_eq_por_id(self):
        a, b, outro = Cliente("Ana", "89999991234", id=1), Cliente("Outra", "89888881234", id=1), Cliente("Ana", "89999991234", id=2)
        self.assertEqual(a, b)
        self.assertNotEqual(a, outro)
        self.assertNotEqual(Cliente("Ana", "89999991234"), Cliente("Ana", "89999991234"))  # sem id: identidade

    def test_id_nao_pode_ser_alterado(self):
        c = Cliente("Ana", "89999991234", id=1)
        with self.assertRaises(ValidacaoError):
            c.id = 2

    def test_serializacao_ida_e_volta(self):
        c = Cliente("Ana", "89999991234", "ana@mail.com", TipoCliente.JURIDICA, "obs", id=1)
        end = c.adicionar_endereco(Endereco("Rua A", "1", "Centro", "Balsas", "MA", "65800-000"))
        c.adicionar_equipamento(Equipamento("Split", "LG", "X", end.id, "9000", "Sala", "SN1"))
        copia = Cliente.from_dict(c.to_dict())
        self.assertEqual(copia.to_dict(), c.to_dict())
        self.assertEqual(copia.equipamentos[0].cliente_id, 1)


class TestEnderecoEEquipamento(unittest.TestCase):
    def test_endereco_campos_obrigatorios(self):
        for args in [("", "1", "B", "C", "MA"), ("R", "", "B", "C", "MA"),
                     ("R", "1", "", "C", "MA"), ("R", "1", "B", "", "MA")]:
            with self.assertRaises(ValidacaoError):
                Endereco(*args)

    def test_endereco_uf_e_cep(self):
        self.assertEqual(Endereco("R", "1", "B", "C", "ma", "65800-000").estado, "MA")
        with self.assertRaises(ValidacaoError):
            Endereco("R", "1", "B", "C", "Maranhão")
        with self.assertRaises(ValidacaoError):
            Endereco("R", "1", "B", "C", "MA", "123")

    def test_endereco_descricao_identifica(self):
        e = Endereco("Rua A", "10", "Centro", "Balsas", "MA", complemento="apto 2")
        self.assertEqual(str(e), "Rua A, 10 (apto 2) - Centro, Balsas/MA")

    def test_rn12_equipamento_exige_tipo_marca_modelo(self):
        for args in [("", "LG", "X"), ("Split", "", "X"), ("Split", "LG", "")]:
            with self.assertRaises(ValidacaoError):
                Equipamento(*args, endereco_id=1)

    def test_equipamento_exige_endereco(self):
        with self.assertRaises(ValidacaoError):
            Equipamento("Split", "LG", "X", endereco_id=None)

    def test_equipamento_opcionais_e_str(self):
        e = Equipamento("Split", "LG", "X", 1)
        self.assertEqual(e.capacidade, "")
        self.assertEqual(str(e), "Split LG X")
        e.capacidade = "12000 BTU"
        self.assertEqual(str(e), "Split LG X 12000 BTU")

    def test_equipamento_inativar(self):
        e = Equipamento("Split", "LG", "X", 1)
        e.inativar()
        self.assertFalse(e.ativo)


class TestTipoServico(unittest.TestCase):
    def test_duracao_padrao_editavel(self):
        t = TipoServico("Limpeza", 60)
        t.duracao_padrao = 75
        self.assertEqual(t.duracao_padrao, 75)

    def test_duracao_invalida(self):
        for d in (0, -5, "60", 24 * 60 + 1, True):
            with self.assertRaises(ValidacaoError):
                TipoServico("Limpeza", d)

    def test_nome_obrigatorio(self):
        with self.assertRaises(ValidacaoError):
            TipoServico(" ", 30)

    def test_str_e_serializacao(self):
        t = TipoServico("Limpeza", 60, id=2)
        self.assertEqual(str(t), "Limpeza (60 min)")
        self.assertEqual(TipoServico.from_dict(t.to_dict()).to_dict(), t.to_dict())


class TestUsuarios(unittest.TestCase):
    def test_usuario_e_abstrato(self):
        with self.assertRaises(TypeError):
            Usuario("A", "a@a.com", "123456")

    def test_entidade_base_e_abstrata(self):
        with self.assertRaises(TypeError):
            EntidadeBase()

    def test_senha_armazenada_como_hash(self):
        u = Profissional("Zé", "ze@x.com", "segredo1")
        d = u.to_dict()
        self.assertNotIn("segredo1", str(d))
        self.assertTrue(d["senha_hash"].startswith("pbkdf2$"))
        self.assertTrue(u.verificar_senha("segredo1"))
        self.assertFalse(u.verificar_senha("errada"))

    def test_hash_usa_salt_diferente(self):
        self.assertNotEqual(gerar_hash_senha("abcdef"), gerar_hash_senha("abcdef"))

    def test_conferir_senha_com_hash_malformado(self):
        self.assertFalse(conferir_senha("x", "lixo"))

    def test_senha_curta_rejeitada(self):
        with self.assertRaises(ValidacaoError):
            Profissional("Zé", "ze@x.com", "123")

    def test_email_obrigatorio_e_valido(self):
        with self.assertRaises(ValidacaoError):
            Profissional("Zé", "", "123456")
        with self.assertRaises(ValidacaoError):
            Profissional("Zé", "invalido", "123456")

    def test_polimorfismo_permissoes_por_perfil(self):
        prof, adm, col = (Profissional("P", "p@x.com", "123456"),
                          Administrador("A", "a@x.com", "123456"),
                          Colaborador("C", "c@x.com", "123456"))
        self.assertTrue(prof.pode("agenda") and prof.pode("cadastros"))
        self.assertFalse(prof.pode("usuarios"))
        self.assertTrue(adm.pode("usuarios") and adm.pode("agenda"))  # herda de Profissional
        self.assertTrue(col.pode("atendimentos"))
        self.assertFalse(col.pode("agenda") or col.pode("usuarios") or col.pode("cadastros"))

    def test_heranca(self):
        self.assertTrue(issubclass(Administrador, Profissional))
        self.assertTrue(issubclass(Profissional, Usuario))
        self.assertIsInstance(Administrador("A", "a@x.com", "123456"), Profissional)

    def test_rn13_colaborador_ve_somente_atribuidos(self):
        col = Colaborador("C", "c@x.com", "123456", id=2)
        self.assertTrue(col.pode_visualizar(novo_atendimento(usuario_id=2)))
        self.assertFalse(col.pode_visualizar(novo_atendimento(usuario_id=1)))
        self.assertTrue(Profissional("P", "p@x.com", "123456", id=1).pode_visualizar(novo_atendimento(usuario_id=9)))

    def test_fabrica_reconstroi_subclasse_correta(self):
        for cls in (Profissional, Colaborador, Administrador):
            u = cls("N", "n@x.com", "123456", id=1)
            copia = usuario_from_dict(u.to_dict())
            self.assertIs(type(copia), cls)
            self.assertTrue(copia.verificar_senha("123456"))

    def test_fabrica_perfil_invalido(self):
        with self.assertRaises(ValidacaoError):
            usuario_from_dict({"perfil": "x", "nome": "N", "email": "n@x.com", "senha_hash": "h"})

    def test_str_repr(self):
        u = Colaborador("Carlos", "c@x.com", "123456", id=4)
        self.assertEqual(str(u), "Carlos <c@x.com> (colaborador)")
        self.assertEqual(repr(u), "Colaborador(id=4, email='c@x.com')")
        self.assertEqual(Colaborador.perfil, Perfil.COLABORADOR)


class TestAtendimento(unittest.TestCase):
    def test_rn03_campos_obrigatorios(self):
        item = [ItemServico(1, "Limpeza", 60)]
        with self.assertRaises(ValidacaoError):
            Atendimento(None, 1, 1, hora(9), 60, item)
        with self.assertRaises(ValidacaoError):
            Atendimento(1, None, 1, hora(9), 60, item)
        with self.assertRaises(ValidacaoError):
            Atendimento(1, 1, 1, "amanhã", 60, item)
        with self.assertRaises(ValidacaoError):
            Atendimento(1, 1, 1, hora(9), 0, item)
        with self.assertRaises(ValidacaoError):
            Atendimento(1, 1, 1, hora(9), 60, [])

    def test_rf05_status_inicial_agendado_e_fim_calculado(self):
        a = novo_atendimento(9, 0, 90)
        self.assertEqual(a.status, StatusAtendimento.AGENDADO)
        self.assertEqual(a.fim, hora(10, 30))

    def test_sobreposicao(self):
        base = novo_atendimento(9, 0, 60)
        self.assertTrue(base.sobrepoe(novo_atendimento(9, 30, 60)))
        self.assertTrue(base.sobrepoe(novo_atendimento(8, 30, 60)))
        self.assertFalse(base.sobrepoe(novo_atendimento(10, 0, 60)))  # encostando não conflita
        self.assertFalse(base.sobrepoe(novo_atendimento(8, 0, 60)))

    def test_rn06_transicoes_permitidas(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        a.registrar_tecnico(servico_realizado="Limpeza dos filtros")
        a.mudar_status("Concluído")
        self.assertEqual(a.status, StatusAtendimento.CONCLUIDO)

    def test_rn06_transicoes_proibidas(self):
        proibidas = [
            (StatusAtendimento.AGENDADO, StatusAtendimento.CONCLUIDO),
            (StatusAtendimento.AGENDADO, StatusAtendimento.PENDENTE),
        ]
        for _, destino in proibidas:
            with self.assertRaises(TransicaoInvalidaError):
                novo_atendimento().mudar_status(destino, motivo="x")

    def test_estados_finais_nao_transitam(self):
        a = novo_atendimento()
        a.cancelar("cliente desistiu")
        for destino in StatusAtendimento:
            with self.assertRaises(TransicaoInvalidaError):
                a.mudar_status(destino, motivo="x")

    def test_status_invalido(self):
        with self.assertRaises(ValidacaoError):
            novo_atendimento().mudar_status("Inexistente")

    def test_rn07_cancelamento_exige_motivo_e_mantem_registro(self):
        a = novo_atendimento()
        with self.assertRaises(ValidacaoError):
            a.cancelar("  ")
        self.assertEqual(a.status, StatusAtendimento.AGENDADO)
        a.cancelar("Cliente viajou")
        self.assertEqual(a.status, StatusAtendimento.CANCELADO)
        self.assertEqual(a.motivo_cancelamento, "Cliente viajou")
        self.assertFalse(a.ocupa_horario)

    def test_rn09_pendente_exige_motivo(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        with self.assertRaises(ValidacaoError):
            a.mudar_status(StatusAtendimento.PENDENTE)
        a.mudar_status(StatusAtendimento.PENDENTE, motivo="Aguardando peça")
        self.assertEqual(a.motivo_pendencia, "Aguardando peça")

    def test_rn09_concluir_exige_descricao_do_servico(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        with self.assertRaises(ValidacaoError):
            a.mudar_status(StatusAtendimento.CONCLUIDO)
        a.registrar_tecnico(diagnostico="Falta de gás")  # só diagnóstico não basta
        with self.assertRaises(ValidacaoError):
            a.mudar_status(StatusAtendimento.CONCLUIDO)
        a.registrar_tecnico(servico_realizado="Recarga de gás")
        a.mudar_status(StatusAtendimento.CONCLUIDO)

    def test_pendente_volta_a_agendado(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        a.mudar_status(StatusAtendimento.PENDENTE, motivo="Peça")
        a.mudar_status(StatusAtendimento.AGENDADO)
        self.assertEqual(a.status, StatusAtendimento.AGENDADO)

    def test_rn08_reagendar_registra_data_hora(self):
        a = novo_atendimento(9)
        agora = datetime(2026, 11, 30, 8, 0)
        a.reagendar(hora(14), usuario_id=7, agora=agora)
        self.assertEqual(a.inicio, hora(14))
        alt = a.alteracoes[-1]
        self.assertEqual((alt.campo, alt.usuario_id, alt.data_hora), ("inicio", 7, agora))
        self.assertIn("09:00", alt.valor_anterior)
        self.assertIn("14:00", alt.valor_novo)

    def test_reagendar_duracao_tambem_registrada(self):
        a = novo_atendimento(9, 0, 60)
        a.reagendar(hora(9), nova_duracao=120)
        self.assertEqual(a.duracao_min, 120)
        self.assertEqual(a.alteracoes[-1].campo, "duracao_min")

    def test_reagendar_nao_permitido_em_andamento(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        with self.assertRaises(TransicaoInvalidaError):
            a.reagendar(hora(15))

    def test_mudanca_de_status_gera_auditoria(self):
        a = novo_atendimento()
        a.cancelar("Teste", usuario_id=3, agora=datetime(2026, 1, 1))
        alt = a.alteracoes[-1]
        self.assertEqual((alt.campo, alt.valor_anterior, alt.valor_novo, alt.motivo),
                         ("status", "Agendado", "Cancelado", "Teste"))

    def test_registro_tecnico_automatico_e_imutavel(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        r = a.registrar_tecnico("Compressor ruim", "Troca", ["Capacitor", " "], "Cliente presente",
                                usuario_id=2, agora=datetime(2026, 12, 1, 10))
        self.assertEqual(r.pecas, ("Capacitor",))
        self.assertEqual(r.data_hora, datetime(2026, 12, 1, 10))
        with self.assertRaises(Exception):
            r.diagnostico = "alterado"
        self.assertIsInstance(a.registros, tuple)

    def test_rn11_correcao_vira_novo_registro(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        a.registrar_tecnico(observacoes="primeira")
        a.registrar_tecnico(observacoes="correção")
        self.assertEqual(len(a.registros), 2)

    def test_registro_tecnico_vazio_rejeitado(self):
        a = novo_atendimento()
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        with self.assertRaises(ValidacaoError):
            a.registrar_tecnico()

    def test_registro_tecnico_nao_em_agendado_nem_cancelado(self):
        a = novo_atendimento()
        with self.assertRaises(TransicaoInvalidaError):
            a.registrar_tecnico(observacoes="cedo demais")
        a.cancelar("x")
        with self.assertRaises(TransicaoInvalidaError):
            a.registrar_tecnico(observacoes="tarde demais")

    def test_dunders(self):
        a, b = novo_atendimento(9), novo_atendimento(8)
        a.id = 1
        self.assertTrue(b < a)
        self.assertEqual(sorted([a, b])[0], b)
        self.assertIn("#1 01/12/2026 09:00-10:00 Limpeza [Agendado]", str(a))
        self.assertIn("Atendimento(id=1", repr(a))

    def test_serializacao_completa(self):
        a = novo_atendimento()
        a.id = 4
        a.mudar_status(StatusAtendimento.EM_ANDAMENTO, usuario_id=2, agora=datetime(2026, 12, 1, 9))
        a.registrar_tecnico("d", "s", ["p"], "o", 2, datetime(2026, 12, 1, 9, 30))
        copia = Atendimento.from_dict(a.to_dict())
        self.assertEqual(copia.to_dict(), a.to_dict())
        self.assertEqual(copia.status, StatusAtendimento.EM_ANDAMENTO)
        self.assertEqual(copia, a)


class TestAgenda(unittest.TestCase):
    def setUp(self):
        self.a1, self.a2, self.a3 = novo_atendimento(14), novo_atendimento(9), novo_atendimento(11)
        for i, a in enumerate((self.a1, self.a2, self.a3), 1):
            a.id = i
        self.agenda = Agenda([self.a1, self.a2, self.a3])

    def test_ordem_cronologica_len_iter_contains(self):
        self.assertEqual(len(self.agenda), 3)
        self.assertEqual(list(self.agenda), [self.a2, self.a3, self.a1])
        self.assertIn(self.a1, self.agenda)
        self.assertEqual(self.agenda[0], self.a2)
        self.assertEqual(repr(self.agenda), "Agenda(3 atendimentos)")

    def test_filtro_por_dia_e_semana(self):
        outro_dia = Atendimento(1, 1, 1, datetime(2026, 12, 3, 9), 60, [ItemServico(1, "L", 60)], id=9)
        proxima_semana = Atendimento(1, 1, 1, datetime(2026, 12, 8, 9), 60, [ItemServico(1, "L", 60)], id=10)
        ag = Agenda(list(self.agenda) + [outro_dia, proxima_semana])
        self.assertEqual(len(ag.do_dia(date(2026, 12, 1))), 3)
        self.assertEqual(len(ag.da_semana(date(2026, 12, 4))), 4)  # seg 30/11 a dom 06/12

    def test_rf15_filtro_por_um_ou_mais_status(self):
        self.a1.cancelar("x")
        self.a2.mudar_status(StatusAtendimento.EM_ANDAMENTO)
        self.assertEqual(len(self.agenda.por_status(StatusAtendimento.CANCELADO)), 1)
        self.assertEqual(len(self.agenda.por_status("Cancelado", "Em andamento")), 2)
        self.assertEqual(len(self.agenda.por_status()), 3)

    def test_ocupacao_distingue_livre_e_ocupado(self):
        faixas = self.agenda.ocupacao(date(2026, 12, 1), 8, 12)
        self.assertEqual([f[2] for f in faixas], ["livre", "ocupado", "livre", "ocupado"])

    def test_cancelado_libera_horario_na_ocupacao(self):
        self.a2.cancelar("x")
        faixas = self.agenda.ocupacao(date(2026, 12, 1), 8, 10)
        self.assertEqual([f[2] for f in faixas], ["livre", "livre"])


class TestRegistroTecnicoTipos(unittest.TestCase):
    def test_item_servico_valida(self):
        with self.assertRaises(ValidacaoError):
            ItemServico(1, "", 60)
        with self.assertRaises(ValidacaoError):
            ItemServico(1, "Limpeza", 0)

    def test_registro_tecnico_dataclass_igualdade(self):
        d = datetime(2026, 1, 1)
        self.assertEqual(RegistroTecnico(d, observacoes="a"), RegistroTecnico(d, observacoes="a"))


if __name__ == "__main__":
    unittest.main()
