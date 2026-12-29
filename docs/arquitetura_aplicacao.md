# Arquitetura da aplicação

A aplicação possui interface Streamlit modularizada, funções de domínio em Python e persistência SQLAlchemy/PostgreSQL. O ponto de entrada é `app.py`.

## Organização dos componentes

```text
app.py                           Entrada e roteamento das 11 etapas
faeg_app/
  bootstrap.py                   Preparação do banco e recursos de execução
  context.py                     Contexto de dados compartilhado entre telas
  core.py                        Operações, consultas e estado da aplicação
  layout.py                      Navegação e cabeçalho
  reporting.py                   Relatórios PDF e Excel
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
    B --> C["bootstrap.py"]
    C --> D["layout.py e theme.py"]
    D --> E{"Etapa selecionada"}
    E --> F["faeg_app/pages"]
    F --> G["core.py e views/"]
    F --> H["reporting.py"]
    G --> I["database/"]
    H --> I
    I --> J[("PostgreSQL - Neon")]
```

O Streamlit processa as interações da interface e acessa o banco por sessões SQLAlchemy. Não existe API REST intermediária.

## Persistência e estado

`faeg_app/core.py` concentra consultas, callbacks, validações e funções de salvamento compartilhadas pelas etapas. `PageContext` organiza dados de apresentação; os formulários utilizam o estado de sessão do Streamlit.

A aplicação chama `exigir_esquema_compativel()` antes de carregar os fretes. A conferência de metadados só mantém resultados positivos por até 60 segundos. As [migrações V018 e V019](V018_plano.md) são aplicadas separadamente.

## Manutenção

A interface permanece organizada em 11 módulos, um por etapa. Os serviços de percurso, abastecimentos, despesas, recebimentos e relatórios possuem arquivos específicos. A suíte em `tests/` cobre comportamentos operacionais e a integridade da estrutura modular.

Os relacionamentos entre entidades estão documentados em [modelo de dados](arquitetura_banco.md) e [diagramas](diagramas/README.md).
