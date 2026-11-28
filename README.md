# Sistema de Gerenciamento de Serviços de Climatização e Refrigeração

Implementação em Python (Programação Orientada a Objetos) do sistema especificado na **TED 03 – SRS**
da disciplina *Análise e Engenharia de Sistemas*, para a **JH Refrigeração** (Balsas – MA).
O sistema centraliza clientes, endereços, equipamentos, catálogo de serviços, agenda, atendimentos
(com registro técnico) e histórico de um prestador autônomo de serviços de ar-condicionado.

**Integrantes**

- Marco Antonio Klepac Neto – 26.1.13779
- Marcos Vinícius Sousa dos Santos
- Phelype Rocha Marques – 26.1.14025
- Thulio Augusto Sousa Barros – 26.1.16657

Unidade curricular: Algoritmos e Programação Avançada · UniBalsas · 2026

---

## Requisitos

- Python **3.10 ou superior** (testado em 3.12)
- Nenhuma dependência externa para executar o sistema (apenas biblioteca padrão)
- `pytest` é **opcional** (só se preferir rodar os testes com ele)

## Instalação

```bash
git clone <URL-DO-REPOSITORIO>
cd projeto

# (opcional) ambiente virtual
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# (opcional) instala o pacote em modo editável e o pytest
pip install -e ".[dev]"
```

> Sem `pip install`, tudo funciona igual: os scripts e os testes já adicionam `src/` ao caminho do Python.

## Carga inicial (persistência)

Cria `data/sistema.json` com o administrador, as configurações e os 5 tipos de serviço
(Instalação, Limpeza, Manutenção, Reparo, Diagnóstico) a partir de `data/dados_iniciais.json`:

```bash
python scripts/seed.py            # carga inicial
python scripts/seed.py --demo     # + um cliente e um agendamento de exemplo
python scripts/seed.py --recriar  # apaga e recria o arquivo de dados
```

Login inicial: **admin@jhrefrigeracao.com** / **admin123** (altere em `data/dados_iniciais.json` antes do seed).

## Iniciar a aplicação

```bash
python -m sistema                      # com src/ no PYTHONPATH (ou após pip install -e .)
# ou, sem instalar:
PYTHONPATH=src python -m sistema       # Windows (PowerShell): $env:PYTHONPATH="src"; python -m sistema
```

Para usar outro arquivo de dados: `SISTEMA_DADOS=/caminho/dados.json python -m sistema`.

O menu permite: ver a tela inicial (agenda do dia e pendências), agenda diária/semanal, buscar e cadastrar
clientes, criar agendamentos (com detecção de conflito e alerta de deslocamento), atualizar status,
registrar o serviço executado, consultar o histórico e cadastrar colaboradores (administrador).

## Executar os testes

```bash
python -m unittest discover -s tests -t . -v     # unittest (não precisa instalar nada)
# ou
pytest                                            # se tiver o pytest instalado
```

A suíte tem **210 testes** e deve terminar com `OK` (100% de sucesso). Ela cobre: criação e validação de
objetos, regras de negócio (RN01–RN16), herança e polimorfismo, métodos especiais, relacionamentos,
persistência/recuperação em JSON, autenticação/permissões e tratamento de erros.

## Estrutura do repositório

```
projeto/
├── README.md
├── pyproject.toml / requirements.txt
├── src/sistema/
│   ├── exceptions.py          # exceções de domínio
│   ├── validacao.py           # validações e normalização
│   ├── models/                # entidades (cliente, usuario, servico, atendimento, agenda)
│   ├── services/              # regras de negócio e casos de uso
│   ├── persistence/           # Repositorio (JSON/memória) e Armazenamento
│   ├── cli.py / __main__.py   # interface de linha de comando
├── tests/                     # test_models, test_services, test_auth, test_persistence, test_cli
├── data/dados_iniciais.json   # carga inicial (admin, configurações, tipos de serviço)
├── scripts/seed.py            # gera data/sistema.json
└── docs/RASTREABILIDADE.md    # SRS → UML → código → testes (+ alterações justificadas)
```

## Programação Orientada a Objetos no projeto (resumo)

| Conceito | Onde |
|---|---|
| Encapsulamento | atributos privados + `@property` com validação (`Cliente`, `Equipamento`, `Atendimento`, `Usuario`…); coleções expostas como `tuple` |
| Herança | `Usuario → Profissional → Administrador`, `Usuario → Colaborador`; `EntidadeBase` para todas as entidades |
| Polimorfismo | `permissoes` e `pode_visualizar()` sobrescritos por perfil; `Repositorio` (JSON/memória); `EnviadorEmail` |
| Abstração | `EntidadeBase`, `Usuario`, `Repositorio`, `EnviadorEmail` (classes abstratas com `ABC`) |
| Métodos especiais | `__str__`, `__repr__`, `__eq__`, `__hash__`, `__lt__`, `__len__`, `__iter__`, `__getitem__`, `__contains__` |
| Associação / Agregação / Composição | veja `docs/RASTREABILIDADE.md` |

## Documentação adicional

`docs/RASTREABILIDADE.md` traz o diagrama de classes, a matriz **RF/RN → código → testes** e o registro das
alterações em relação à especificação original.
