# Evolução técnica

O [histórico](../CHANGELOG.md) identifica as entregas concluídas. As possibilidades abaixo dependem de avaliação operacional.

| Área | Disponível na série 1.3 | Evolução em análise |
| --- | --- | --- |
| Acesso | Google, lista de contas e ambientes separados | Permissões por função e auditoria ampliada |
| Dados | Migrações manuais até V025 e conferência do esquema | Automatizar verificações de recuperação e retenção |
| Persistência | Protocolos, controle de edição e cópias por titular | Ensaiar maior concorrência com pagamentos e despesas |
| Qualidade | Testes isolados e conferência web responsiva | Repetir medições em Android físico e redes móveis |
| Arquitetura | Painel e 11 módulos de etapas | Separar mais responsabilidades de `core.py` |
| Operação | Simulador, roteiro e estimativa de consumo | Avaliar orçamentos e conciliação de consumo medido |
| Indicadores | Agenda, caixa e relatórios sob demanda | Avaliar cenários de maior volume e tempos de exportação |

As mudanças mantêm a separação entre negociação comercial, execução física e apuração financeira. O histórico de fretes, ciclos, despesas e recebimentos permanece associado aos respectivos identificadores.
