"""Clientes, endereços, equipamentos e busca (RF01, RF02, RF03, RF12)."""

import copy
import re
from dataclasses import dataclass
from datetime import datetime

from ..exceptions import RegistroEmUsoError, ValidacaoError
from ..models import Cliente, Endereco, Equipamento, TipoCliente
from ..validacao import normalizar_telefone, normalizar_texto
from .permissoes import exigir

_CAMPOS_CLIENTE = {"nome", "telefone", "email", "tipo", "observacoes"}
_CAMPOS_EQUIPAMENTO = {"tipo", "marca", "modelo", "endereco_id", "capacidade",
                       "local_instalacao", "numero_serie"}


@dataclass(frozen=True)
class ResultadoBusca:
    """Linha do resultado de RF12: nome, telefone e data do último atendimento."""

    cliente: Cliente
    ultimo_atendimento: datetime = None

    @property
    def nome(self):
        return self.cliente.nome

    @property
    def telefone(self):
        return self.cliente.telefone_formatado


class ClienteService:
    def __init__(self, db):
        self._db = db

    # --- RF01 ----------------------------------------------------------------
    def alertas_duplicidade(self, telefone, ignorar_id=None):
        """RN15: clientes ativos com o mesmo telefone."""
        digitos = normalizar_telefone(telefone)
        return [c for c in self._db.clientes.values()
                if c.ativo and c.telefone == digitos and c.id != ignorar_id]

    def _mensagens_duplicidade(self, cliente):
        return [f"Telefone já cadastrado para o cliente ativo '{c.nome}' (id {c.id})."
                for c in self.alertas_duplicidade(cliente.telefone, cliente.id)]

    def cadastrar_cliente(self, ator, nome, telefone, email=None, tipo=TipoCliente.FISICA,
                          observacoes=""):
        """Retorna ``(cliente, alertas)``; alerta de telefone duplicado não bloqueia."""
        exigir(ator, "cadastros")
        cliente = Cliente(nome, telefone, email, tipo, observacoes)  # valida RN01
        alertas = self._mensagens_duplicidade(cliente)
        cliente.id = self._db.proximo_id("clientes")
        self._db.clientes[cliente.id] = cliente
        self._db.salvar()
        return cliente, alertas

    def editar_cliente(self, ator, cliente_id, **campos):
        exigir(ator, "cadastros")
        invalidos = set(campos) - _CAMPOS_CLIENTE
        if invalidos:
            raise ValidacaoError(f"Campos não editáveis: {', '.join(sorted(invalidos))}.")
        rascunho = copy.deepcopy(self._db.obter_cliente(cliente_id))
        for campo, valor in campos.items():
            setattr(rascunho, campo, valor)  # qualquer erro aborta sem alterar o original
        self._db.clientes[cliente_id] = rascunho
        self._db.salvar()
        return rascunho, self._mensagens_duplicidade(rascunho)

    def inativar_cliente(self, ator, cliente_id):
        exigir(ator, "cadastros")
        self._db.obter_cliente(cliente_id).inativar()
        self._db.salvar()

    def reativar_cliente(self, ator, cliente_id):
        exigir(ator, "cadastros")
        self._db.obter_cliente(cliente_id).reativar()
        self._db.salvar()

    def consultar_cliente(self, ator, cliente_id):
        exigir(ator, "cadastros")
        return self._db.obter_cliente(cliente_id)

    def excluir_cliente(self, ator, cliente_id):
        """RN10: cliente com histórico só pode ser inativado."""
        exigir(ator, "cadastros")
        cliente = self._db.obter_cliente(cliente_id)
        if self._db.atendimentos_do_cliente(cliente_id):
            raise RegistroEmUsoError(
                f"O cliente '{cliente.nome}' possui histórico e não pode ser excluído; inative-o."
            )
        del self._db.clientes[cliente_id]
        self._db.salvar()

    # --- RF02 ----------------------------------------------------------------
    def adicionar_endereco(self, ator, cliente_id, logradouro, numero, bairro, cidade, estado,
                           cep="", complemento=""):
        exigir(ator, "cadastros")
        cliente = self._db.obter_cliente(cliente_id)
        endereco = Endereco(logradouro, numero, bairro, cidade, estado, cep, complemento)
        endereco.id = self._db.proximo_id("enderecos")
        cliente.adicionar_endereco(endereco)
        self._db.salvar()
        return endereco

    def remover_endereco(self, ator, cliente_id, endereco_id):
        exigir(ator, "cadastros")
        if any(a.endereco_id == endereco_id for a in self._db.atendimentos_do_cliente(cliente_id)):
            raise RegistroEmUsoError("Endereço usado em atendimentos não pode ser removido.")
        self._db.obter_cliente(cliente_id).remover_endereco(endereco_id)
        self._db.salvar()

    # --- RF03 ----------------------------------------------------------------
    def adicionar_equipamento(self, ator, cliente_id, endereco_id, tipo, marca, modelo,
                              capacidade="", local_instalacao="", numero_serie=""):
        exigir(ator, "cadastros")
        cliente = self._db.obter_cliente(cliente_id)
        equipamento = Equipamento(tipo, marca, modelo, endereco_id, capacidade,
                                  local_instalacao, numero_serie)
        cliente.obter_endereco(endereco_id)  # valida antes de gastar um id
        equipamento.id = self._db.proximo_id("equipamentos")
        cliente.adicionar_equipamento(equipamento)
        self._db.salvar()
        return equipamento

    def editar_equipamento(self, ator, cliente_id, equipamento_id, **campos):
        exigir(ator, "cadastros")
        invalidos = set(campos) - _CAMPOS_EQUIPAMENTO
        if invalidos:
            raise ValidacaoError(f"Campos não editáveis: {', '.join(sorted(invalidos))}.")
        cliente = self._db.obter_cliente(cliente_id)
        equipamento = cliente.obter_equipamento(equipamento_id)
        rascunho = copy.deepcopy(equipamento)
        for campo, valor in campos.items():
            setattr(rascunho, campo, valor)
        cliente.obter_endereco(rascunho.endereco_id)
        for campo in campos:
            setattr(equipamento, campo, getattr(rascunho, campo))
        self._db.salvar()
        return equipamento

    def inativar_equipamento(self, ator, cliente_id, equipamento_id):
        exigir(ator, "cadastros")
        self._db.obter_cliente(cliente_id).obter_equipamento(equipamento_id).inativar()
        self._db.salvar()

    def excluir_equipamento(self, ator, cliente_id, equipamento_id):
        """RN10: equipamento com histórico só pode ser inativado."""
        exigir(ator, "cadastros")
        cliente = self._db.obter_cliente(cliente_id)
        cliente.obter_equipamento(equipamento_id)
        if self._db.atendimentos_do_equipamento(cliente_id, equipamento_id):
            raise RegistroEmUsoError("Equipamento com histórico não pode ser excluído; inative-o.")
        cliente.remover_equipamento(equipamento_id)
        self._db.salvar()

    # --- RF12 ----------------------------------------------------------------
    def buscar_clientes(self, ator, termo, incluir_inativos=False):
        """Busca parcial por nome, telefone ou endereço, sem distinção de acentos/caixa."""
        exigir(ator, "cadastros")
        texto = normalizar_texto(termo)
        if not texto:
            raise ValidacaoError("Informe um termo de busca.")
        digitos = re.sub(r"\D", "", str(termo))
        resultados = []
        for cliente in self._db.clientes.values():
            if not cliente.ativo and not incluir_inativos:
                continue
            achou = texto in normalizar_texto(cliente.nome)
            achou = achou or (len(digitos) >= 3 and digitos in cliente.telefone)
            achou = achou or any(texto in normalizar_texto(e.descricao) for e in cliente.enderecos)
            if achou:
                resultados.append(ResultadoBusca(cliente, self._ultimo_atendimento(cliente.id)))
        return sorted(resultados, key=lambda r: normalizar_texto(r.nome))

    def _ultimo_atendimento(self, cliente_id):
        inicios = [a.inicio for a in self._db.atendimentos_do_cliente(cliente_id) if a.ocupa_horario]
        return max(inicios, default=None)
