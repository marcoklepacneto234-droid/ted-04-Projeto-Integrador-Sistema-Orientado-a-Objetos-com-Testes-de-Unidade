"""Testes das regras de negócio nos serviços (clientes, catálogo, agenda, histórico, permissões)."""

from datetime import date, datetime, timedelta

from sistema.exceptions import (
    ConflitoHorarioError,
    NaoEncontradoError,
    PermissaoNegadaError,
    RegistroEmUsoError,
    TransicaoInvalidaError,
    ValidacaoError,
)
from sistema.models import StatusAtendimento, TipoCliente

from .helpers import DIA, BaseSistema, hora


class TestClienteService(BaseSistema):
    def test_rf01_cadastro_valido(self):
        c, alertas = self.clientes.cadastrar_cliente(self.admin, "Bruno", "(89) 98888-0000", "b@x.com",
                                                     TipoCliente.JURIDICA, "obs")
        self.assertIsNotNone(c.id)
        self.assertEqual(alertas, [])
        self.assertIs(self.db.clientes[c.id], c)

    def test_rf01_impede_salvar_sem_obrigatorios(self):
        antes = len(self.db.clientes)
        for nome, tel in (("", "89999991234"), ("Bruno", "")):
            with self.assertRaises(ValidacaoError):
                self.clientes.cadastrar_cliente(self.admin, nome, tel)
        self.assertEqual(len(self.db.clientes), antes)

    def test_rn15_alerta_telefone_duplicado_sem_bloquear(self):
        c, alertas = self.clientes.cadastrar_cliente(self.admin, "Outra Ana", "89 99999-1234")
        self.assertEqual(len(alertas), 1)
        self.assertIn("Ana Souza", alertas[0])
        self.assertIn(c.id, self.db.clientes)

    def test_rn15_cliente_inativo_nao_gera_alerta(self):
        self.clientes.inativar_cliente(self.admin, self.cliente.id)
        _, alertas = self.clientes.cadastrar_cliente(self.admin, "Outra", "89999991234")
        self.assertEqual(alertas, [])

    def test_editar_cliente_e_atomicidade(self):
        self.clientes.editar_cliente(self.admin, self.cliente.id, nome="Ana Maria", observacoes="VIP")
        self.assertEqual(self.db.clientes[self.cliente.id].nome, "Ana Maria")
        with self.assertRaises(ValidacaoError):
            self.clientes.editar_cliente(self.admin, self.cliente.id, nome="Novo", telefone="123")
        self.assertEqual(self.db.clientes[self.cliente.id].nome, "Ana Maria")  # nada foi aplicado

    def test_editar_campo_nao_permitido(self):
        with self.assertRaises(ValidacaoError):
            self.clientes.editar_cliente(self.admin, self.cliente.id, ativo=False)

    def test_editar_telefone_para_duplicado_alerta(self):
        outro, _ = self.clientes.cadastrar_cliente(self.admin, "Bruno", "89 98888-0000")
        _, alertas = self.clientes.editar_cliente(self.admin, outro.id, telefone="89999991234")
        self.assertEqual(len(alertas), 1)

    def test_inativar_e_reativar(self):
        self.clientes.inativar_cliente(self.admin, self.cliente.id)
        self.assertFalse(self.cliente.ativo)
        self.clientes.reativar_cliente(self.admin, self.cliente.id)
        self.assertTrue(self.cliente.ativo)

    def test_rn10_cliente_com_historico_nao_pode_ser_excluido(self):
        self.agendar(9)
        with self.assertRaises(RegistroEmUsoError):
            self.clientes.excluir_cliente(self.admin, self.cliente.id)
        self.assertIn(self.cliente.id, self.db.clientes)

    def test_cliente_sem_historico_pode_ser_excluido(self):
        c, _ = self.clientes.cadastrar_cliente(self.admin, "Temp", "89 97777-0000")
        self.clientes.excluir_cliente(self.admin, c.id)
        self.assertNotIn(c.id, self.db.clientes)

    def test_cliente_inexistente(self):
        with self.assertRaises(NaoEncontradoError):
            self.clientes.consultar_cliente(self.admin, 999)

    def test_rf02_multiplos_enderecos_na_ficha(self):
        self.assertEqual(len(self.clientes.consultar_cliente(self.admin, self.cliente.id).enderecos), 2)

    def test_endereco_ids_globais_unicos(self):
        outro, _ = self.clientes.cadastrar_cliente(self.admin, "Bruno", "89 98888-0000")
        e = self.clientes.adicionar_endereco(self.admin, outro.id, "Rua Z", "1", "Centro", "Balsas", "MA")
        self.assertNotIn(e.id, (self.end1.id, self.end2.id))

    def test_rf03_equipamento_vinculado_a_cliente_e_endereco(self):
        self.assertEqual(self.equip.cliente_id, self.cliente.id)
        self.assertEqual(self.equip.endereco_id, self.end1.id)
        self.assertIn(self.equip, self.cliente.equipamentos)

    def test_rf03_equipamento_com_endereco_de_outro_cliente(self):
        outro, _ = self.clientes.cadastrar_cliente(self.admin, "Bruno", "89 98888-0000")
        with self.assertRaises(NaoEncontradoError):
            self.clientes.adicionar_equipamento(self.admin, outro.id, self.end1.id, "Split", "LG", "X")

    def test_rf03_editar_equipamento(self):
        self.clientes.editar_equipamento(self.admin, self.cliente.id, self.equip.id,
                                         capacidade="18000 BTU", endereco_id=self.end2.id)
        self.assertEqual(self.equip.capacidade, "18000 BTU")
        self.assertEqual(self.equip.endereco_id, self.end2.id)

    def test_rf03_editar_equipamento_endereco_invalido_nao_altera(self):
        with self.assertRaises(NaoEncontradoError):
            self.clientes.editar_equipamento(self.admin, self.cliente.id, self.equip.id,
                                             marca="Samsung", endereco_id=999)
        self.assertEqual(self.equip.marca, "LG")

    def test_rn12_editar_equipamento_sem_marca(self):
        with self.assertRaises(ValidacaoError):
            self.clientes.editar_equipamento(self.admin, self.cliente.id, self.equip.id, marca="")

    def test_rn10_equipamento_com_historico_so_inativa(self):
        self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.limpeza.id,
                                      hora(9), equipamento_id=self.equip.id)
        with self.assertRaises(RegistroEmUsoError):
            self.clientes.excluir_equipamento(self.admin, self.cliente.id, self.equip.id)
        self.clientes.inativar_equipamento(self.admin, self.cliente.id, self.equip.id)
        self.assertFalse(self.equip.ativo)

    def test_equipamento_sem_historico_pode_ser_excluido(self):
        self.clientes.excluir_equipamento(self.admin, self.cliente.id, self.equip.id)
        self.assertEqual(self.cliente.equipamentos, ())

    def test_remover_endereco_usado_em_atendimento(self):
        self.agendar(9)
        with self.assertRaises(RegistroEmUsoError):
            self.clientes.remover_endereco(self.admin, self.cliente.id, self.end1.id)

    def test_rf12_busca_parcial_por_nome_sem_acento_e_caixa(self):
        self.assertEqual([r.nome for r in self.clientes.buscar_clientes(self.admin, "souz")], ["Ana Souza"])
        self.clientes.cadastrar_cliente(self.admin, "José Antônio", "89 97777-0000")
        self.assertEqual(len(self.clientes.buscar_clientes(self.admin, "JOSE ANTON")), 1)

    def test_rf12_busca_por_telefone_parcial(self):
        self.assertEqual(len(self.clientes.buscar_clientes(self.admin, "99999-12")), 1)

    def test_rf12_busca_por_endereco(self):
        self.assertEqual(len(self.clientes.buscar_clientes(self.admin, "flores")), 1)
        self.assertEqual(len(self.clientes.buscar_clientes(self.admin, "bairro novo")), 1)

    def test_rf12_resultado_traz_nome_telefone_e_ultimo_atendimento(self):
        self.agendar(9)
        self.agendar(14, dia=DIA + timedelta(days=2))
        r = self.clientes.buscar_clientes(self.admin, "ana")[0]
        self.assertEqual(r.telefone, "(89) 99999-1234")
        self.assertEqual(r.ultimo_atendimento, hora(14, dia=DIA + timedelta(days=2)))

    def test_rf12_sem_resultado_devolve_lista_vazia(self):
        self.assertEqual(self.clientes.buscar_clientes(self.admin, "inexistente"), [])

    def test_rf12_termo_vazio(self):
        with self.assertRaises(ValidacaoError):
            self.clientes.buscar_clientes(self.admin, "  ")

    def test_busca_ignora_inativos_por_padrao(self):
        self.clientes.inativar_cliente(self.admin, self.cliente.id)
        self.assertEqual(self.clientes.buscar_clientes(self.admin, "ana"), [])
        self.assertEqual(len(self.clientes.buscar_clientes(self.admin, "ana", incluir_inativos=True)), 1)


class TestCatalogoService(BaseSistema):
    def test_rf04_tipos_iniciais(self):
        nomes = {t.nome for t in self.catalogo.listar(self.admin)}
        self.assertEqual(nomes, {"Instalação", "Limpeza", "Manutenção", "Reparo", "Diagnóstico"})

    def test_carga_inicial_nao_duplica(self):
        self.assertEqual(self.catalogo.carregar_tipos_iniciais(), [])
        self.assertEqual(len(self.db.tipos_servico), 5)

    def test_rn16_editar_duracao_padrao(self):
        self.catalogo.editar(self.admin, self.limpeza.id, duracao_padrao=45)
        self.assertEqual(self.db.tipos_servico[self.limpeza.id].duracao_padrao, 45)

    def test_editar_invalido_nao_altera(self):
        with self.assertRaises(ValidacaoError):
            self.catalogo.editar(self.admin, self.limpeza.id, nome="Novo nome", duracao_padrao=0)
        self.assertEqual(self.limpeza.nome, "Limpeza")

    def test_cadastrar_novo_tipo(self):
        t = self.catalogo.cadastrar(self.admin, "Higienização", 50)
        self.assertIn(t, self.catalogo.listar(self.admin))

    def test_servico_usado_so_inativa(self):
        self.agendar(9)
        with self.assertRaises(RegistroEmUsoError):
            self.catalogo.excluir(self.admin, self.limpeza.id)
        self.catalogo.inativar(self.admin, self.limpeza.id)
        self.assertNotIn(self.limpeza, self.catalogo.listar(self.admin))
        self.assertIn(self.limpeza, self.catalogo.listar(self.admin, apenas_ativos=False))

    def test_servico_nao_usado_pode_ser_excluido(self):
        t = self.catalogo.cadastrar(self.admin, "Temporário", 30)
        self.catalogo.excluir(self.admin, t.id)
        self.assertNotIn(t.id, self.db.tipos_servico)

    def test_colaborador_nao_gerencia_catalogo(self):
        with self.assertRaises(PermissaoNegadaError):
            self.catalogo.cadastrar(self.colab, "X", 30)


class TestAgendamento(BaseSistema):
    def test_rf05_cria_com_status_agendado_e_aparece_na_agenda(self):
        a = self.agendar(9)
        self.assertEqual(a.status, StatusAtendimento.AGENDADO)
        self.assertIn(a, self.agenda.agenda_dia(self.admin, DIA))

    def test_rf04_duracao_padrao_preenchida_automaticamente(self):
        self.assertEqual(self.agendar(9, tipo=self.limpeza).duracao_min, 60)
        self.assertEqual(self.agendar(12, tipo=self.reparo).duracao_min, 120)

    def test_rf04_profissional_pode_modificar_duracao(self):
        self.assertEqual(self.agendar(9, duracao=30).duracao_min, 30)

    def test_rn03_exige_cliente_endereco_servico(self):
        with self.assertRaises(NaoEncontradoError):
            self.agenda.criar_agendamento(self.admin, 999, self.end1.id, self.limpeza.id, hora(9))
        with self.assertRaises(NaoEncontradoError):
            self.agenda.criar_agendamento(self.admin, self.cliente.id, 999, self.limpeza.id, hora(9))
        with self.assertRaises(NaoEncontradoError):
            self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, 999, hora(9))
        with self.assertRaises(ValidacaoError):
            self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.limpeza.id, "amanhã")

    def test_nao_agenda_cliente_inativo(self):
        self.clientes.inativar_cliente(self.admin, self.cliente.id)
        with self.assertRaises(ValidacaoError):
            self.agendar(9)

    def test_nao_agenda_servico_inativo(self):
        self.catalogo.inativar(self.admin, self.limpeza.id)
        with self.assertRaises(ValidacaoError):
            self.agendar(9)

    def test_equipamento_deve_estar_ativo_e_no_endereco(self):
        with self.assertRaises(ValidacaoError):
            self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end2.id, self.limpeza.id,
                                          hora(9), equipamento_id=self.equip.id)
        self.clientes.inativar_equipamento(self.admin, self.cliente.id, self.equip.id)
        with self.assertRaises(ValidacaoError):
            self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.limpeza.id,
                                          hora(9), equipamento_id=self.equip.id)

    def test_rf06_conflito_identifica_atendimento_e_sugere_horario(self):
        primeiro = self.agendar(9)
        with self.assertRaises(ConflitoHorarioError) as ctx:
            self.agendar(9, 30)
        self.assertEqual(ctx.exception.conflitante, primeiro)
        self.assertEqual(ctx.exception.sugestao, hora(10))
        self.assertIn("10:00", str(ctx.exception))

    def test_rf06_conflito_nao_grava_nada(self):
        self.agendar(9)
        with self.assertRaises(ConflitoHorarioError):
            self.agendar(9)
        self.assertEqual(len(self.db.atendimentos), 1)

    def test_rf06_horarios_encostados_nao_conflitam(self):
        self.agendar(9)
        self.agendar(10)
        self.assertEqual(len(self.db.atendimentos), 2)

    def test_rf06_sugestao_pula_bloco_de_atendimentos_seguidos(self):
        self.agendar(9)
        self.agendar(10)
        self.agendar(11)
        with self.assertRaises(ConflitoHorarioError) as ctx:
            self.agendar(9, 30)
        self.assertEqual(ctx.exception.sugestao, hora(12))

    def test_rf06_sugestao_considera_duracao_nova(self):
        self.agendar(9)          # 9-10
        self.agendar(10, 30)     # 10:30-11:30
        with self.assertRaises(ConflitoHorarioError) as ctx:
            self.agendar(9, 30, duracao=60)  # cabe em 10:00? não (10:00-11:00 bate com 10:30)
        self.assertEqual(ctx.exception.sugestao, hora(11, 30))

    def test_rn04_cancelado_nao_gera_conflito(self):
        a = self.agendar(9)
        self.agenda.cancelar(self.admin, a.id, "Cliente desistiu")
        self.assertEqual(self.agendar(9).status, StatusAtendimento.AGENDADO)

    def test_rn04_profissionais_diferentes_nao_conflitam(self):
        self.agendar(9)
        outro = self.auth.cadastrar_usuario(self.admin, "Outro", "outro@jh.com", "abcdef")
        a2 = self.agendar(9, usuario_id=outro.id)
        self.assertEqual(a2.usuario_id, outro.id)

    def test_nao_atribui_a_usuario_inativo(self):
        self.auth.inativar_usuario(self.admin, self.colab.id)
        with self.assertRaises(ValidacaoError):
            self.agendar(9, usuario_id=self.colab.id)

    def test_rf14_alerta_deslocamento_nao_bloqueia(self):
        self.agendar(9, endereco=self.end1)  # termina 10:00
        r = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end2.id, self.limpeza.id,
                                          hora(10, 15))
        self.assertEqual(len(r.alertas), 1)
        self.assertIn("Intervalo insuficiente", r.alertas[0])
        self.assertIn(r.atendimento.id, self.db.atendimentos)  # foi salvo mesmo assim

    def test_rf14_sem_alerta_com_intervalo_suficiente(self):
        self.agendar(9, endereco=self.end1)
        r = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end2.id, self.limpeza.id,
                                          hora(10, 30))
        self.assertEqual(r.alertas, [])

    def test_rf14_sem_alerta_no_mesmo_endereco(self):
        self.agendar(9, endereco=self.end1)
        r = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.limpeza.id,
                                          hora(10, 5))
        self.assertEqual(r.alertas, [])

    def test_rf14_alerta_com_atendimento_seguinte(self):
        self.agendar(11, endereco=self.end1)
        r = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end2.id, self.limpeza.id,
                                          hora(9, 50))  # termina 10:50, próximo 11:00 em outro endereço
        self.assertEqual(len(r.alertas), 1)

    def test_rf14_tempo_de_deslocamento_configuravel(self):
        self.db.config["tempo_deslocamento_min"] = 5
        self.agendar(9, endereco=self.end1)
        r = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end2.id, self.limpeza.id,
                                          hora(10, 15))
        self.assertEqual(r.alertas, [])


class TestAlteracaoECancelamento(BaseSistema):
    def test_rf08_alterar_horario_registra_data_hora(self):
        a = self.agendar(9)
        agora = datetime(2026, 11, 30, 18, 0)
        self.agenda.alterar_horario(self.admin, a.id, hora(15), agora=agora)
        self.assertEqual(a.inicio, hora(15))
        self.assertEqual(a.alteracoes[-1].data_hora, agora)
        self.assertEqual(a.alteracoes[-1].usuario_id, self.admin.id)

    def test_rf08_alterar_verifica_conflito_novamente(self):
        self.agendar(9)
        b = self.agendar(11)
        with self.assertRaises(ConflitoHorarioError):
            self.agenda.alterar_horario(self.admin, b.id, hora(9, 30))
        self.assertEqual(b.inicio, hora(11))
        self.assertEqual(b.alteracoes, ())

    def test_rf08_alterar_para_o_proprio_horario_nao_conflita_consigo(self):
        a = self.agendar(9)
        self.agenda.alterar_horario(self.admin, a.id, hora(9, 15))
        self.assertEqual(a.inicio, hora(9, 15))

    def test_rf08_alterar_duracao(self):
        a = self.agendar(9)
        self.agenda.alterar_horario(self.admin, a.id, hora(9), nova_duracao=90)
        self.assertEqual(a.duracao_min, 90)

    def test_rf08_cancelar_exige_motivo_e_mantem_registro(self):
        a = self.agendar(9)
        with self.assertRaises(ValidacaoError):
            self.agenda.cancelar(self.admin, a.id, "")
        self.agenda.cancelar(self.admin, a.id, "Cliente viajou")
        self.assertIn(a.id, self.db.atendimentos)
        self.assertEqual(a.status, StatusAtendimento.CANCELADO)

    def test_cancelado_nao_pode_ser_reagendado(self):
        a = self.agendar(9)
        self.agenda.cancelar(self.admin, a.id, "x")
        with self.assertRaises(TransicaoInvalidaError):
            self.agenda.alterar_horario(self.admin, a.id, hora(15))

    def test_alterar_com_alerta_de_deslocamento(self):
        self.agendar(9, endereco=self.end1)
        b = self.agendar(15, endereco=self.end2)
        r = self.agenda.alterar_horario(self.admin, b.id, hora(10, 10))
        self.assertEqual(len(r.alertas), 1)


class TestAtendimentoFluxo(BaseSistema):
    def test_fluxo_completo(self):
        a = self.agendar(9)
        a2 = self.agenda.atualizar_status(self.admin, a.id, "Em andamento")
        self.assertEqual(a2.status, StatusAtendimento.EM_ANDAMENTO)
        self.agenda.registrar_tecnico(self.admin, a.id, diagnostico="Filtro sujo",
                                      servico_realizado="Limpeza completa", pecas=["Filtro"],
                                      observacoes="Cliente satisfeito")
        self.agenda.atualizar_status(self.admin, a.id, StatusAtendimento.CONCLUIDO)
        self.assertEqual(a.status, StatusAtendimento.CONCLUIDO)
        self.assertEqual(a.registros[0].usuario_id, self.admin.id)

    def test_rn06_transicao_invalida_via_servico(self):
        a = self.agendar(9)
        with self.assertRaises(TransicaoInvalidaError):
            self.agenda.atualizar_status(self.admin, a.id, "Concluído")

    def test_rn09_concluir_sem_descricao(self):
        a = self.agendar(9)
        self.agenda.atualizar_status(self.admin, a.id, "Em andamento")
        with self.assertRaises(ValidacaoError):
            self.agenda.atualizar_status(self.admin, a.id, "Concluído")

    def test_rn09_pendente_sem_motivo(self):
        a = self.agendar(9)
        self.agenda.atualizar_status(self.admin, a.id, "Em andamento")
        with self.assertRaises(ValidacaoError):
            self.agenda.atualizar_status(self.admin, a.id, "Pendente")
        self.agenda.atualizar_status(self.admin, a.id, "Pendente", motivo="Falta peça")
        self.assertEqual(a.motivo_pendencia, "Falta peça")


class TestVisualizacoes(BaseSistema):
    def test_rf07_agenda_diaria_em_ordem_cronologica(self):
        tarde, manha, meio = self.agendar(15), self.agendar(8), self.agendar(11)
        self.assertEqual(list(self.agenda.agenda_dia(self.admin, DIA)), [manha, meio, tarde])

    def test_rf07_agenda_semanal_agrupa_por_dia_e_mostra_ocupacao(self):
        self.agendar(9)
        self.agendar(9, dia=DIA + timedelta(days=2))
        semana = self.agenda.agenda_semana(self.admin, DIA)
        self.assertEqual(len(semana), 7)
        self.assertEqual(list(semana)[0], date(2026, 11, 30))
        self.assertEqual(len(semana[date(2026, 12, 1)]), 1)
        self.assertEqual(len(semana[date(2026, 12, 2)]), 0)
        faixas = self.agenda.ocupacao_semana(self.admin, DIA, 8, 11)[date(2026, 12, 1)]
        self.assertEqual([f[2] for f in faixas], ["livre", "ocupado", "livre"])

    def test_rf15_filtro_por_status(self):
        a, b = self.agendar(9), self.agendar(11)
        self.agenda.cancelar(self.admin, b.id, "x")
        self.assertEqual(list(self.agenda.agenda_dia(self.admin, DIA, status=["Cancelado"])), [b])
        self.assertEqual(len(self.agenda.agenda_dia(self.admin, DIA, status=["Agendado", "Cancelado"])), 2)

    def test_rf16_tela_inicial_do_dia_e_pendentes_anteriores(self):
        ontem = DIA - timedelta(days=1)
        antigo = self.agendar(9, dia=ontem)
        self.agenda.atualizar_status(self.admin, antigo.id, "Em andamento")
        self.agenda.atualizar_status(self.admin, antigo.id, "Pendente", motivo="Peça")
        tarde, manha = self.agendar(15), self.agendar(8)
        cancelado = self.agendar(11)
        self.agenda.cancelar(self.admin, cancelado.id, "x")
        tela = self.agenda.tela_inicial(self.admin, DIA.date())
        self.assertEqual(list(tela.do_dia), [manha, tarde])
        self.assertEqual(list(tela.pendentes_anteriores), [antigo])

    def test_rf16_pendente_de_hoje_nao_entra_nas_anteriores(self):
        a = self.agendar(9)
        self.agenda.atualizar_status(self.admin, a.id, "Em andamento")
        self.agenda.atualizar_status(self.admin, a.id, "Pendente", motivo="Peça")
        self.assertEqual(len(self.agenda.tela_inicial(self.admin, DIA.date()).pendentes_anteriores), 0)


class TestHistorico(BaseSistema):
    def _concluir(self, a):
        self.agenda.atualizar_status(self.admin, a.id, "Em andamento")
        self.agenda.registrar_tecnico(self.admin, a.id, servico_realizado="Feito")
        self.agenda.atualizar_status(self.admin, a.id, "Concluído")

    def test_rf11_mais_recente_primeiro_e_so_finalizados(self):
        antigo = self.agendar(9, dia=DIA - timedelta(days=30))
        recente = self.agendar(9, dia=DIA - timedelta(days=2))
        futuro = self.agendar(9, dia=DIA + timedelta(days=2))
        self._concluir(antigo)
        self._concluir(recente)
        self.assertEqual(self.agenda.historico(self.admin, cliente_id=self.cliente.id), [recente, antigo])
        self.assertNotIn(futuro, self.agenda.historico(self.admin, cliente_id=self.cliente.id))

    def test_rn07_cancelado_permanece_no_historico(self):
        a = self.agendar(9)
        self.agenda.cancelar(self.admin, a.id, "x")
        self.assertEqual(self.agenda.historico(self.admin, cliente_id=self.cliente.id), [a])

    def test_rf11_filtros_equipamento_tipo_periodo(self):
        a1 = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.limpeza.id,
                                           hora(9, dia=DIA - timedelta(days=10)),
                                           equipamento_id=self.equip.id).atendimento
        a2 = self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.reparo.id,
                                           hora(9, dia=DIA - timedelta(days=5))).atendimento
        self._concluir(a1)
        self._concluir(a2)
        h = self.agenda.historico
        self.assertEqual(h(self.admin, equipamento_id=self.equip.id), [a1])
        self.assertEqual(h(self.admin, cliente_id=self.cliente.id, tipo_servico_id=self.reparo.id), [a2])
        self.assertEqual(h(self.admin, cliente_id=self.cliente.id, de=date(2026, 11, 25)), [a2])
        self.assertEqual(h(self.admin, cliente_id=self.cliente.id, ate=date(2026, 11, 22)), [a1])

    def test_rf11_exige_cliente_ou_equipamento(self):
        with self.assertRaises(ValidacaoError):
            self.agenda.historico(self.admin)

    def test_rn11_historico_nao_tem_operacao_de_exclusao(self):
        self.assertFalse(hasattr(self.agenda, "excluir_atendimento"))
        self.assertFalse(hasattr(self.agenda, "excluir_registro"))


class TestPermissoes(BaseSistema):
    def _atribuir(self, usuario):
        return self.agenda.criar_agendamento(self.admin, self.cliente.id, self.end1.id, self.limpeza.id,
                                             hora(9), usuario_id=usuario.id).atendimento

    def test_rn13_colaborador_so_ve_atribuidos_na_agenda(self):
        meu = self._atribuir(self.colab)
        outro = self.agendar(15)  # do administrador
        self.assertEqual(list(self.agenda.agenda_dia(self.colab, DIA)), [meu])
        self.assertNotIn(outro, self.agenda.agenda_semana(self.colab, DIA)[DIA.date()])

    def test_rn13_colaborador_nao_acessa_atendimento_alheio(self):
        outro = self.agendar(15)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.obter_atendimento(self.colab, outro.id)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.atualizar_status(self.colab, outro.id, "Em andamento")
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.registrar_tecnico(self.colab, outro.id, observacoes="x")

    def test_colaborador_atualiza_e_registra_seus_atendimentos(self):
        meu = self._atribuir(self.colab)
        self.agenda.atualizar_status(self.colab, meu.id, "Em andamento")
        self.agenda.registrar_tecnico(self.colab, meu.id, servico_realizado="Feito")
        self.agenda.atualizar_status(self.colab, meu.id, "Concluído")
        self.assertEqual(self.agenda.historico(self.colab, cliente_id=self.cliente.id), [meu])

    def test_colaborador_historico_so_dos_proprios(self):
        meu, outro = self._atribuir(self.colab), self.agendar(15)
        self.agenda.cancelar(self.admin, outro.id, "x")
        self.agenda.atualizar_status(self.colab, meu.id, "Em andamento")
        self.agenda.registrar_tecnico(self.colab, meu.id, servico_realizado="Feito")
        self.agenda.atualizar_status(self.colab, meu.id, "Concluído")
        self.assertEqual(self.agenda.historico(self.colab, cliente_id=self.cliente.id), [meu])

    def test_colaborador_nao_cria_altera_nem_cancela(self):
        meu = self._atribuir(self.colab)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.criar_agendamento(self.colab, self.cliente.id, self.end1.id, self.limpeza.id, hora(11))
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.alterar_horario(self.colab, meu.id, hora(13))
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.cancelar(self.colab, meu.id, "x")

    def test_colaborador_nao_gerencia_cadastros(self):
        with self.assertRaises(PermissaoNegadaError):
            self.clientes.cadastrar_cliente(self.colab, "X", "89999991234")
        with self.assertRaises(PermissaoNegadaError):
            self.clientes.buscar_clientes(self.colab, "ana")

    def test_usuario_inativo_perde_acesso(self):
        self.auth.inativar_usuario(self.admin, self.colab.id)
        with self.assertRaises(PermissaoNegadaError):
            self.agenda.agenda_dia(self.colab, DIA)

    def test_sem_ator_e_negado(self):
        with self.assertRaises(PermissaoNegadaError):
            self.clientes.cadastrar_cliente(None, "X", "89999991234")
