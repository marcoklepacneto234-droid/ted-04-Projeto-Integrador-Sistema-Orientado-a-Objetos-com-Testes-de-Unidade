"""Carga inicial: cria o arquivo de dados com administrador, configurações e tipos de serviço.

Uso::

    python scripts/seed.py                 # cria data/sistema.json (não sobrescreve)
    python scripts/seed.py --recriar       # apaga e recria
    python scripts/seed.py --demo          # também cadastra um cliente e um agendamento de exemplo
"""

import argparse
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "src"))

from sistema.models import TipoServico  # noqa: E402
from sistema.persistence import Armazenamento, RepositorioJSON  # noqa: E402
from sistema.services import AgendaService, AuthService, ClienteService  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dados", default=str(RAIZ / "data" / "dados_iniciais.json"))
    parser.add_argument("--saida", default=str(RAIZ / "data" / "sistema.json"))
    parser.add_argument("--recriar", action="store_true")
    parser.add_argument("--demo", action="store_true")
    args = parser.parse_args()

    saida = Path(args.saida)
    if saida.exists():
        if not args.recriar:
            print(f"{saida} já existe. Use --recriar para apagar e criar novamente.")
            return 1
        saida.unlink()

    inicial = json.loads(Path(args.dados).read_text(encoding="utf-8"))
    db = Armazenamento(RepositorioJSON(saida))
    db.carregar()
    db.config.update(inicial.get("config", {}))

    for item in inicial["tipos_servico"]:
        tipo = TipoServico(item["nome"], item["duracao_padrao"])
        tipo.id = db.proximo_id("tipos_servico")
        db.tipos_servico[tipo.id] = tipo

    adm = inicial["administrador"]
    admin = AuthService(db).criar_usuario_inicial(adm["nome"], adm["email"], adm["senha_inicial"])
    print(f"Dados criados em {saida}")
    print(f"Administrador: {admin.email} / senha inicial: {adm['senha_inicial']} (troque-a em produção)")

    if args.demo:
        clientes, agenda = ClienteService(db), AgendaService(db)
        cliente, _ = clientes.cadastrar_cliente(admin, "Maria das Dores", "(89) 99123-4567", "maria@exemplo.com")
        end = clientes.adicionar_endereco(admin, cliente.id, "Rua das Palmeiras", "120", "Centro", "Balsas", "MA", "65800-000")
        eq = clientes.adicionar_equipamento(admin, cliente.id, end.id, "Split", "Samsung", "WindFree", "12000 BTU", "Sala")
        amanha = (datetime.now() + timedelta(days=1)).replace(hour=9, minute=0, second=0, microsecond=0)
        agenda.criar_agendamento(admin, cliente.id, end.id, 2, amanha, equipamento_id=eq.id)
        print("Dados de demonstração cadastrados (cliente Maria das Dores + 1 agendamento).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
