# Arquitetura da aplicação

A aplicação possui interface Streamlit modularizada, funções de domínio em Python e persistência SQLAlchemy/PostgreSQL. O ponto de entrada é `app.py`.

## Organização dos componentes

```text
app.py                           Entrada e roteamento das 11 etapas
faeg_app/
  acesso.py                      Login, autorização e sessão
  ambientes.py e virada.py       Escolha da base e liberação manual do destino
  bootstrap.py                   Conferência do esquema
  painel.py e agenda_ui.py       Acesso às pendências operacionais
  gravacao.py e registros.py     Proteção dos comandos e consulta de protocolos
  recuperacao.py                 Cópias de trabalho por conta
  roteiro_web.py e mapa_roteiro.py  Paradas, compartilhamento e mapa do roteiro
  roteiro_ui.py e simulador_ui.py   Planejamento da ficha e estimativas
  context.py                     Contexto de dados compartilhado entre telas
  core.py                        Operações, consultas e estado da aplicação
  layout.py                      Navegação e cabeçalho
  relatorios_ui.py e reporting.py  Filtros, relatórios e geração de arquivos
  exportacao_selecao.py          Planilhas filtradas
  theme.py                       Identidade visual
  erros.py                       Tratamento de erros de interface
  rascunhos_ui.py                Salvamento e retomada de rascunhos
  pages/                         Interface das 11 etapas
database/                         Modelos, regras transacionais e persistência
views/                            Componentes de percurso e consumo
assets/                           Estilos e logotipo
tests/                            Testes automatizados
```

O formulário da Etapa 7 fica em `views/formulario_despesa.py`. O serviço `database/despesas.py` valida o lançamento, mantém o abastecimento associado e grava o histórico das correções.

## Fluxo de execução

```mermaid
flowchart TD
    A["app.py"] --> B["Configuração do Streamlit"]
    B --> C["Acesso privado e Google"]
    C --> D["Escolha e validação da base da sessão"]
    D --> E["Conferência do esquema e de gravações pendentes"]
    E --> F["Painel e 11 etapas"]
    F --> G["Consultas e comandos da operação"]
    G --> I["SQLAlchemy no destino selecionado"]
    I --> J[("PostgreSQL no Neon")]
    F --> H["Filtros e relatórios"]
    H --> K["PDF e Excel sob demanda"]
```

O Streamlit processa as interações da interface e acessa o banco por sessões SQLAlchemy. Não existe API REST intermediária.

## Persistência e estado

`faeg_app/core.py` concentra consultas, callbacks, validações e funções de salvamento compartilhadas pelas etapas. `PageContext` organiza dados de apresentação; os formulários utilizam o estado de sessão do Streamlit.

O acesso e a liberação do destino vêm antes das leituras operacionais. `exigir_esquema_compativel()` confere a estrutura. As [migrações até V025](guia_execucao.md) são externas. A troca de ambiente limpa a ficha, revalida o destino e mantém a autenticação válida.

Na etapa 9, as abas do Streamlit processam apenas a seleção corrente. Os filtros são preservados entre abas. A etapa 10 pagina a apresentação e a escolha do frete após a filtragem em memória. O cálculo e o Excel da seleção usam o conjunto inteiro. Os downloads adiados recebem os dados já selecionados e dispensam uma nova leitura da sessão. A base completa é preparada em uma ação separada.

## Manutenção

A interface permanece organizada em 11 módulos, um por etapa. Os serviços de percurso, abastecimentos, despesas, recebimentos e relatórios possuem arquivos específicos. A suíte em `tests/` cobre comportamentos operacionais e a integridade da estrutura modular.

Os relacionamentos entre entidades estão documentados em [modelo de dados](arquitetura_banco.md) e [diagramas](diagramas/README.md).
