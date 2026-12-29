# F03 · V018 e V019 · Janela de entrega e execução da coleta
29/12/2026 · Procedimento de implantação

Os scripts são manuais e separados da inicialização. A V018 antecede a V019. Valide primeiro em PostgreSQL descartável e confirme o destino antes da execução no ambiente autorizado.

## Escopo e compatibilidade

- Alvo proposto para PostgreSQL com catálogo que inclua `pg_attribute.attgenerated` e `attidentity`. Confirmar a versão e o esquema real antes de qualquer execução. A V018 espera a tabela comum `public.viagens` já existente, com `id_viagem`. Se o alvo for outro, interromper e revisar o plano.
- Acrescentar, quando ausentes, `janela_entrega_inicio` e `janela_entrega_fim` como horários locais sem fuso, com a precisão padrão de seis casas decimais, opcionais e sem valor inicial. O contrato aceita também a precisão explícita 6. Não converter tipos, atribuir horários aos fretes antigos ou excluir dados.
- A V018 não instala o sistema em banco vazio nem aplica migrações históricas. A candidata substitui a chamada de sincronização automática por uma verificação de metadados no início. Verifica a presença das tabelas e colunas mapeadas e confere tipos e nulidade dos dois horários. O sucesso fica em cache por até 60 segundos. Um erro de compatibilidade interrompe o fluxo antes de carregar os fretes.
- A rotina legada de sincronização ainda existe em `database/models.py`. Não executar esse módulo como programa para esta migração. Ele contém outras mudanças, inclusive atualização de históricos. O restante da aplicação mantém suas funções normais de gravação fora do piloto.

## Sequência de homologação e implantação

A sequência abaixo é um plano para uma base descartável autorizada. Os testes desta entrega não comprovam permissões, sintaxe aceita pelo servidor, duração de bloqueios, restauração nem gravação na infraestrutura da FAEG.

1. **Identificar a base.** Verificar o ambiente, a versão do PostgreSQL, o banco, o esquema e a identificação da candidata. Usar uma base de homologação sem dados reais. Conferir o destino do cliente SQL antes de abrir os arquivos. Não registrar credenciais no relatório.
2. **Preparar recuperação.** Validar uma cópia de segurança e demonstrar sua restauração em outro ambiente isolado. Registrar referência da cópia, responsável, horários e versão anterior da aplicação. Guardar as contagens e uma amostra fictícia dos campos que devem permanecer iguais, incluindo código do frete, rota, horários, totais e lançamentos relacionados.
3. **Conferir a estrutura.** Usar [V018_conferencia.sql](V018_conferencia.sql) em modo somente leitura. Esperar duas linhas e comparar o banco e o esquema com o alvo registrado. A consulta examina apenas metadados. Seguir a decisão da tabela abaixo.
4. **Aplicar quando necessário.** Reservar uma janela sem uso concorrente. [etapa3_janela_entrega.sql](etapa3_janela_entrega.sql) é a versão V018 revisada e substitui a minuta da etapa 3. Usar um executor que pare no primeiro erro e respeite a transação do arquivo. A operação pede bloqueio exclusivo da tabela. O limite de espera é de 5 segundos e o de cada comando é de 30 segundos. Se houver erro, desfazer a transação ainda aberta e verificar o estado antes de qualquer nova tentativa.
5. **Repetir a conferência.** Exigir dois resultados COMPATIVEL. Conferir a preservação de todos os registros, os horários já informados e a ausência de preenchimento das novas colunas em fretes antigos. Verificar uma repetição controlada na base descartável e confirmar que nenhuma coluna ou valor se duplica.
6. **Aplicar a [V019](V019_execucao_coleta.sql).** Conferir a existência de `execucao_coleta` em `public.viagens` como `VARCHAR(12)` opcional, sem valor padrão, geração nem identidade. Interromper em caso de divergência. Manter nulos os históricos sem classificação. A escolha por frete admite `propria`, `terceiros` ou nulo. O roteiro usa os mesmos limites de bloqueio da V018.
7. **Verificar a aplicação.** Em uma base de teste com dados fictícios, ensaiar abertura, criação, edição, rascunho, consulta e reabertura de fretes individuais e em ciclo. Validar a janela das 14h às 16h, o limite de 13h, horários reais vazios e virada de dia. Repetir os 27 casos, a concorrência e a repetição após perda de conexão. Conferir que a abertura não executa alterações de esquema nem atualiza históricos.
8. **Registrar o resultado.** Anotar identificação da revisão e do script, evidências antes e depois, duração e divergências na F03. Na implantação, repetir as conferências, manter o acesso restrito e comparar a identificação exibida com a revisão publicada.

| Resultado da conferência | Decisão |
| --- | --- |
| Duas linhas COMPATIVEL | Não reaplicar em operação normal. Seguir para a validação da aplicação. |
| Uma ou duas linhas PENDENTE e as demais COMPATIVEL | Prosseguir à aplicação apenas após os preparativos. Uma coluna já compatível é preservada. |
| BLOQUEAR_ALVO, BLOQUEAR_TIPO, contagem inesperada ou erro | Parar. Identificar a diferença. Não converter, apagar ou renomear uma coluna automaticamente. |

## Recuperação

Se a conexão cair e o resultado da transação ficar incerto, conferir novamente os metadados antes de repetir. Se o SQL já estiver confirmado e a candidata falhar, interromper novas gravações e validar a versão anterior em homologação com as duas colunas preservadas. A versão antiga tem sincronização na abertura e precisa de revisão antes da retomada. Evitar uma reversão por exclusão de colunas, pois elas podem conter horários preenchidos. Em caso de dano aos dados, reconciliar as operações posteriores e usar o procedimento de restauração previamente ensaiado.

## Recuperação da execução de coleta

Preservar também a coluna da V019 em caso de retorno de código. Se a V018 já estiver confirmada e a V019 falhar, revisar a estrutura e retomar somente a etapa pendente. O aplicativo exige as três colunas. O rollback de código não desfaz lançamentos posteriores.
