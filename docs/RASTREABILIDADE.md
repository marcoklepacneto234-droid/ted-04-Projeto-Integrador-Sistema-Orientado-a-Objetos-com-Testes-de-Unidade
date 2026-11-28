# Rastreabilidade: SRS (TED 03) → Modelagem → Código → Testes

> **Atenção:** o diagrama abaixo foi derivado do *modelo conceitual de dados* (SRS 13.3 e 13.4) e dos
> casos de uso (13.1) da TED 03. **Compare-o com o Diagrama de Classes UML oficial da equipe** e registre
> na seção 4 qualquer diferença antes de entregar.

## 1. Diagrama de classes implementado

```mermaid
classDiagram
    direction LR
    class EntidadeBase {
        <<abstract>>
        +id
        +to_dict()*
        +from_dict()*
    }
    class Cliente {
        +nome
        +telefone
        +email
        +tipo
        +ativo
        +adicionar_endereco()
        +adicionar_equipamento()
        +inativar()
    }
    class Endereco {
        +logradouro
        +numero
        +bairro
        +cidade
        +estado
        +cep
    }
    class Equipamento {
        +tipo
        +marca
        +modelo
        +capacidade
        +endereco_id
        +ativo
    }
    class TipoServico {
        +nome
        +duracao_padrao
        +ativo
    }
    class Atendimento {
        +inicio
        +duracao_min
        +status
        +mudar_status()
        +reagendar()
        +cancelar()
        +registrar_tecnico()
    }
    class ItemServico
    class RegistroTecnico
    class AlteracaoHistorico
    class Usuario {
        <<abstract>>
        +nome
        +email
        +permissoes*
        +pode_visualizar()*
        +verificar_senha()
    }
    class Profissional
    class Administrador
    class Colaborador
    class Agenda {
        +do_dia()
        +da_semana()
        +por_status()
    }
    EntidadeBase <|-- Cliente
    EntidadeBase <|-- Endereco
    EntidadeBase <|-- Equipamento
    EntidadeBase <|-- TipoServico
    EntidadeBase <|-- Atendimento
    EntidadeBase <|-- Usuario
    Usuario <|-- Profissional
    Profissional <|-- Administrador
    Usuario <|-- Colaborador
    Cliente "1" *-- "0..*" Endereco : composição
    Cliente "1" o-- "0..*" Equipamento : agregação
    Endereco "1" <-- "0..*" Equipamento : vinculado a
    Atendimento "1" *-- "1..*" ItemServico : composição
    Atendimento "1" *-- "0..*" RegistroTecnico : composição
    Atendimento "1" *-- "0..*" AlteracaoHistorico : composição
    Atendimento "0..*" --> "1" Cliente : associação (cliente_id)
    Atendimento "0..*" --> "1" Endereco : associação (endereco_id)
    Atendimento "0..*" --> "0..1" Equipamento : associação (equipamento_id)
    Atendimento "0..*" --> "1" Usuario : responsável (usuario_id)
    ItemServico ..> TipoServico : referencia
    Agenda o-- "0..*" Atendimento : agregação
```

## 2. Entidades do modelo conceitual (SRS 13.3) → classes

| Entidade da SRS | Classe | Arquivo |
|---|---|---|
| Usuário | `Usuario` (abstrata) + `Profissional`, `Administrador`, `Colaborador` | `models/usuario.py` |
| Cliente | `Cliente` | `models/cliente.py` |
| Endereço | `Endereco` | `models/cliente.py` |
| Equipamento | `Equipamento` | `models/cliente.py` |
| Tipo de serviço | `TipoServico` | `models/servico.py` |
| Atendimento | `Atendimento` | `models/atendimento.py` |
| Item de serviço | `ItemServico` | `models/atendimento.py` |
| Registro técnico | `RegistroTecnico` (imutável) | `models/atendimento.py` |
| Histórico de alterações | `AlteracaoHistorico` (imutável) | `models/atendimento.py` |

## 3. Matriz de rastreabilidade

### Requisitos funcionais

| Req. | Implementação | Testes (classe) |
|---|---|---|
| RF01 Gerenciar clientes | `Cliente`; `ClienteService.cadastrar_cliente/editar_cliente/inativar_cliente/consultar_cliente/excluir_cliente` | `TestCliente`, `TestClienteService` |
| RF02 Endereços | `Endereco`; `Cliente.adicionar_endereco`; `ClienteService.adicionar_endereco/remover_endereco` | `TestCliente`, `TestEnderecoEEquipamento`, `TestClienteService` |
| RF03 Equipamentos | `Equipamento`; `Cliente.adicionar_equipamento`; `ClienteService.*_equipamento` | `TestEnderecoEEquipamento`, `TestClienteService` |
| RF04 Catálogo de serviços | `TipoServico`, `TIPOS_INICIAIS`; `CatalogoService` | `TestTipoServico`, `TestCatalogoService` |
| RF05 Criar agendamentos | `AgendaService.criar_agendamento` | `TestAgendamento` |
| RF06 Detectar conflitos | `encontrar_conflitos`, `proximo_horario_disponivel`, `ConflitoHorarioError` | `TestAgendamento` |
| RF07 Visualizar agenda | `Agenda.do_dia/da_semana/ocupacao`; `AgendaService.agenda_dia/agenda_semana/ocupacao_semana` | `TestAgenda`, `TestVisualizacoes` |
| RF08 Alterar e cancelar | `AgendaService.alterar_horario/cancelar`; `Atendimento.reagendar/cancelar`; `AlteracaoHistorico` | `TestAlteracaoECancelamento`, `TestAtendimento` |
| RF09 Status | `StatusAtendimento`, `TRANSICOES`, `Atendimento.mudar_status` | `TestAtendimento`, `TestAtendimentoFluxo` |
| RF10 Serviços executados | `RegistroTecnico`, `Atendimento.registrar_tecnico`, `AgendaService.registrar_tecnico` | `TestAtendimento`, `TestAtendimentoFluxo` |
| RF11 Histórico | `AgendaService.historico` | `TestHistorico` |
| RF12 Buscar clientes | `ClienteService.buscar_clientes`, `ResultadoBusca` | `TestClienteService` |
| RF13 Autenticar | `AuthService.autenticar/validar_sessao`, `Sessao` | `TestAutenticacao` |
| RF14 Alerta de deslocamento | `AgendaService.alertas_deslocamento` | `TestAgendamento` |
| RF15 Filtrar por status | `Agenda.por_status` | `TestAgenda`, `TestVisualizacoes` |
| RF16 Tela inicial | `AgendaService.tela_inicial`, `TelaInicial` | `TestVisualizacoes` |
| RF17 Usuários e permissões | `AuthService.cadastrar_usuario/inativar_usuario/...`; perfis em `usuario.py` | `TestGestaoUsuarios`, `TestUsuarios`, `TestPermissoes` |
| RF18 Recuperar senha | `AuthService.solicitar_recuperacao_senha/redefinir_senha`, `EnviadorEmail` | `TestRecuperacaoSenha` |
| RF19–RF22 | **Não implementados** (futuros, fora do MVP conforme SRS 7.8 e 14) | — |

### Regras de negócio

| Regra | Onde é garantida | Teste |
|---|---|---|
| RN01 nome e telefone | `Cliente.nome/telefone` | `test_rn01_*` |
| RN02 cliente com vários endereços/equipamentos; equipamento de um cliente e de um endereço | `Cliente.adicionar_equipamento`, `Equipamento.endereco_id` | `test_rn02_*` |
| RN03 agendamento completo | `Atendimento.__init__`, `AgendaService.criar_agendamento` | `test_rn03_*` |
| RN04 sem sobreposição (exceto cancelado) | `AgendaService._verificar_conflito`, `Atendimento.ocupa_horario` | `test_rn04_*`, `test_rf06_*` |
| RN05 alerta de deslocamento | `AgendaService.alertas_deslocamento` | `test_rf14_*` |
| RN06 transições de status | `TRANSICOES` | `test_rn06_*` |
| RN07 cancelamento com motivo, sem excluir | `Atendimento.mudar_status` | `test_rn07_*` |
| RN08 alteração de horário registrada | `Atendimento.reagendar`, `AlteracaoHistorico` | `test_rn08_*` |
| RN09 concluir exige descrição; pendente exige motivo | `Atendimento.mudar_status` | `test_rn09_*` |
| RN10 só inativar se houver histórico | `ClienteService.excluir_*`, `CatalogoService.excluir` | `test_rn10_*` |
| RN11 histórico imutável | `RegistroTecnico`/`AlteracaoHistorico` (`frozen`); sem operação de exclusão | `test_rn11_*` |
| RN12 equipamento com tipo, marca e modelo | `Equipamento` | `test_rn12_*` |
| RN13 autenticação e escopo do colaborador | `Usuario.pode_visualizar`, `exigir()` | `TestPermissoes` |
| RN14 LGPD | Dados pessoais usados apenas pelos serviços do sistema; senhas só como hash | `test_senha_armazenada_como_hash` (parcial) |
| RN15 alerta de telefone duplicado | `ClienteService.alertas_duplicidade` | `test_rn15_*` |
| RN16 duração padrão editável | `TipoServico.duracao_padrao`, `CatalogoService.editar` | `test_rn16_*` |

### Requisitos não funcionais

| Req. | Situação |
|---|---|
| RNF02 Desempenho (≤ 3 s) | Atendido na prática (coleções em memória); sem teste de carga automatizado |
| RNF03 Segurança | **Parcial:** senhas com PBKDF2-SHA256 + salt e controle de acesso por perfil implementados e testados. HTTPS não se aplica à interface de terminal |
| RNF05 Backup diário | **Não implementado.** O arquivo `data/sistema.json` é gravado de forma atômica e pode ser copiado; rotina diária de backup fica como evolução |
| RNF08 Manutenibilidade | Código modular em camadas (models/services/persistence), docstrings e testes |
| RNF01, RNF06, RNF07 | Dependem de interface web/hospedagem; **fora do escopo** desta entrega |

## 4. Alterações em relação à especificação (justificadas)

| # | Alteração | Justificativa |
|---|---|---|
| 1 | Interface em **linha de comando** em vez de aplicação web responsiva | A atividade avalia POO, persistência e testes em Python; a camada de serviços é independente da interface e pode ser reutilizada por uma API/web |
| 2 | Persistência em **arquivo JSON** | Permitido pela atividade; abstraída por `Repositorio` (há também `RepositorioMemoria`), permitindo trocar por banco de dados sem alterar os serviços |
| 3 | Entidade **Usuário** modelada como hierarquia (`Profissional`, `Administrador`, `Colaborador`) | Representa os perfis do Quadro 3 e demonstra herança/polimorfismo. `Administrador` herda de `Profissional` porque, inicialmente, o profissional exerce também a função de administrador (SRS seção 6) |
| 4 | Classe **`Agenda`** adicionada | Coleção que encapsula as visões diária/semanal/por status (RF07, RF15); não existe como entidade persistida |
| 5 | Atendimento referencia cliente, endereço, equipamento e responsável **por id** | Facilita a persistência em JSON; a validação de vínculo é feita nos serviços |
| 6 | **Histórico (RF11)** lista atendimentos *Concluídos* e *Cancelados* | Interpretação de "serviços realizados anteriormente" + RN07 (cancelado permanece no histórico) |
| 7 | Reagendamento permitido apenas em atendimentos *Agendado* ou *Pendente* | Coerência com RN06: atendimento em andamento/finalizado não muda de horário |
| 8 | Registro técnico permitido apenas após o início do atendimento (*Em andamento*, *Pendente*, *Concluído*) | Evita registrar execução antes de ela ocorrer |
| 9 | Tempo de deslocamento (30 min) e timeout de sessão (30 min) como **configurações** | A SRS fala em "configurado" e "determinado período"; valores padrão definidos pela equipe |
| 10 | Recuperação de senha com código temporário e envio por `EnviadorEmail` (console por padrão) | A SRS exige envio por e-mail; a implementação SMTP real fica atrás da interface abstrata |
