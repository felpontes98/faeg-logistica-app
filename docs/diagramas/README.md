# Diagramas de modelagem

Os diagramas representam a arquitetura e os fluxos do Sistema Web FAEG. Foram criados em [Mermaid](https://mermaid.js.org/), formato compatível com a visualização de arquivos Markdown no GitHub.

| Diagrama | Finalidade | Notação |
| --- | --- | --- |
| [Casos de uso](casos_uso.md) | Funcionalidades e atores | Fluxograma funcional |
| [Componentes](componentes.md) | Dependências entre os módulos | Fluxograma de componentes |
| [Classes](classes.md) | Estruturas de domínio e associações | `classDiagram` |
| [Entidade-relacionamento](entidade_relacionamento.md) | Tabelas, chaves e cardinalidades | `erDiagram` |
| [Sequências](sequencias.md) | Cadastro, saídas, despesas e relatórios sob demanda | `sequenceDiagram` |
| [Atividades](atividades.md) | Preenchimento e fechamento | Fluxograma de atividades |
| [Estados](estados.md) | Situações operacionais e financeiras | `stateDiagram-v2` |
| [Implantação](implantacao.md) | Aplicação, navegador e banco | Fluxograma de implantação |

O sistema usa Streamlit e SQLAlchemy sem uma API REST intermediária. Os estados e casos de uso são conceituais. O diagrama entidade-relacionamento acompanha as 23 tabelas ORM definidas em `database/models.py`.
