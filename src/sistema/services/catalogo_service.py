"""Catálogo de tipos de serviço (RF04, RN16)."""

from ..exceptions import RegistroEmUsoError
from ..models import TIPOS_INICIAIS, TipoServico
from .permissoes import exigir


class CatalogoService:
    def __init__(self, db):
        self._db = db

    def carregar_tipos_iniciais(self):
        """Carga inicial dos cinco tipos de RF04, só se o catálogo estiver vazio."""
        if self._db.tipos_servico:
            return []
        criados = []
        for nome, duracao in TIPOS_INICIAIS:
            tipo = TipoServico(nome, duracao)
            tipo.id = self._db.proximo_id("tipos_servico")
            self._db.tipos_servico[tipo.id] = tipo
            criados.append(tipo)
        self._db.salvar()
        return criados

    def listar(self, ator, apenas_ativos=True):
        exigir(ator, "catalogo")
        tipos = self._db.tipos_servico.values()
        return sorted((t for t in tipos if t.ativo or not apenas_ativos), key=lambda t: t.nome)

    def cadastrar(self, ator, nome, duracao_padrao):
        exigir(ator, "catalogo")
        tipo = TipoServico(nome, duracao_padrao)
        tipo.id = self._db.proximo_id("tipos_servico")
        self._db.tipos_servico[tipo.id] = tipo
        self._db.salvar()
        return tipo

    def editar(self, ator, tipo_id, nome=None, duracao_padrao=None):
        exigir(ator, "catalogo")
        tipo = self._db.obter_tipo_servico(tipo_id)
        novo_nome = tipo.nome if nome is None else nome
        nova_duracao = tipo.duracao_padrao if duracao_padrao is None else duracao_padrao
        TipoServico(novo_nome, nova_duracao)  # valida antes de alterar o original
        tipo.nome, tipo.duracao_padrao = novo_nome, nova_duracao
        self._db.salvar()
        return tipo

    def inativar(self, ator, tipo_id):
        exigir(ator, "catalogo")
        self._db.obter_tipo_servico(tipo_id).inativar()
        self._db.salvar()

    def excluir(self, ator, tipo_id):
        """Serviços já utilizados só podem ser inativados (RF04)."""
        exigir(ator, "catalogo")
        tipo = self._db.obter_tipo_servico(tipo_id)
        if self._db.atendimentos_com_tipo(tipo_id):
            raise RegistroEmUsoError(
                f"O serviço '{tipo.nome}' já foi utilizado e não pode ser excluído; inative-o."
            )
        del self._db.tipos_servico[tipo_id]
        self._db.salvar()
