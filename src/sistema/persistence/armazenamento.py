"""Armazenamento: coleções em memória sincronizadas com um :class:`Repositorio`."""

from ..exceptions import NaoEncontradoError
from ..models import Atendimento, Cliente, TipoServico, usuario_from_dict
from .repositorio import Repositorio

VERSAO_ESQUEMA = 1
CONFIG_PADRAO = {
    "tempo_deslocamento_min": 30,   # RF14 / RN05
    "timeout_sessao_min": 30,       # RF13
}
_COLECOES = ("usuarios", "clientes", "tipos_servico", "atendimentos", "enderecos", "equipamentos")


class Armazenamento:
    """Mantém usuários, clientes, catálogo e atendimentos (CRUD em memória + salvar/carregar)."""

    def __init__(self, repositorio):
        if not isinstance(repositorio, Repositorio):
            raise TypeError("repositorio deve ser uma instância de Repositorio.")
        self._repo = repositorio
        self.config = dict(CONFIG_PADRAO)
        self.usuarios = {}
        self.clientes = {}
        self.tipos_servico = {}
        self.atendimentos = {}
        self._contadores = {c: 0 for c in _COLECOES}

    # --- persistência --------------------------------------------------------
    def carregar(self):
        dados = self._repo.carregar() or {}
        self.config = {**CONFIG_PADRAO, **dados.get("config", {})}
        self.usuarios = {u["id"]: usuario_from_dict(u) for u in dados.get("usuarios", [])}
        self.clientes = {c["id"]: Cliente.from_dict(c) for c in dados.get("clientes", [])}
        self.tipos_servico = {t["id"]: TipoServico.from_dict(t) for t in dados.get("tipos_servico", [])}
        self.atendimentos = {a["id"]: Atendimento.from_dict(a) for a in dados.get("atendimentos", [])}
        salvos = dados.get("contadores", {})
        self._contadores = {c: int(salvos.get(c, 0)) for c in _COLECOES}
        self._contadores["usuarios"] = max(self._contadores["usuarios"], *self.usuarios, 0)
        self._contadores["clientes"] = max(self._contadores["clientes"], *self.clientes, 0)
        self._contadores["tipos_servico"] = max(self._contadores["tipos_servico"], *self.tipos_servico, 0)
        self._contadores["atendimentos"] = max(self._contadores["atendimentos"], *self.atendimentos, 0)
        for cliente in self.clientes.values():
            for e in cliente.enderecos:
                self._contadores["enderecos"] = max(self._contadores["enderecos"], e.id)
            for q in cliente.equipamentos:
                self._contadores["equipamentos"] = max(self._contadores["equipamentos"], q.id)

    def salvar(self):
        self._repo.salvar({
            "versao": VERSAO_ESQUEMA,
            "config": self.config,
            "contadores": self._contadores,
            "usuarios": [u.to_dict() for u in self.usuarios.values()],
            "clientes": [c.to_dict() for c in self.clientes.values()],
            "tipos_servico": [t.to_dict() for t in self.tipos_servico.values()],
            "atendimentos": [a.to_dict() for a in self.atendimentos.values()],
        })

    # --- identificadores -----------------------------------------------------
    def proximo_id(self, colecao):
        self._contadores[colecao] += 1
        return self._contadores[colecao]

    # --- consultas -----------------------------------------------------------
    @staticmethod
    def _obter(colecao, id, rotulo):
        try:
            return colecao[id]
        except KeyError:
            raise NaoEncontradoError(f"{rotulo} {id} não encontrado(a).") from None

    def obter_usuario(self, id):
        return self._obter(self.usuarios, id, "Usuário")

    def obter_cliente(self, id):
        return self._obter(self.clientes, id, "Cliente")

    def obter_tipo_servico(self, id):
        return self._obter(self.tipos_servico, id, "Tipo de serviço")

    def obter_atendimento(self, id):
        return self._obter(self.atendimentos, id, "Atendimento")

    def atendimentos_do_cliente(self, cliente_id):
        return [a for a in self.atendimentos.values() if a.cliente_id == cliente_id]

    def atendimentos_do_equipamento(self, cliente_id, equipamento_id):
        return [a for a in self.atendimentos.values()
                if a.cliente_id == cliente_id and a.equipamento_id == equipamento_id]

    def atendimentos_com_tipo(self, tipo_servico_id):
        return [a for a in self.atendimentos.values()
                if any(i.tipo_servico_id == tipo_servico_id for i in a.itens)]
