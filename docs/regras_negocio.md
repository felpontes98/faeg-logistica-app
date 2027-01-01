# Regras de negócio — Sistema Web FAEG

Este documento estabelece os critérios utilizados no cadastro, planejamento, execução e fechamento de fretes individuais e ciclos operacionais.

## RN-01 — Frete e ciclo

- **Frete:** contratação comercial individual, identificada por código, cliente, carga, documentos, coleta, entrega, negociação e recebimentos próprios.
- **Ciclo:** agrupamento operacional de um ou mais fretes que compartilham planejamento, deslocamentos ou despesas. Na operação dedicada, registramos o retorno com um único frete como individual. Agrupamos múltiplos fretes de retorno em um ciclo de retorno.
- Cada frete mantém sua negociação individual. O ciclo consolida as receitas dos fretes vinculados e não distribui despesas comuns automaticamente.
- O vínculo ao ciclo usa o identificador interno do banco, evitando reunir ciclos históricos homônimos por aproximação textual.

## RN-02 — Cadastro e continuidade

O cadastro compreende identificação da frota, dados do frete e documentos, cliente, negociação, coleta, entrega e despesas. A aplicação permite salvar e retomar um **rascunho** com campos incompletos. O rascunho não integra receitas, despesas ou indicadores até seu salvamento definitivo. O salvamento como frete definitivo verifica os relacionamentos obrigatórios.

## RN-02A — Identificação dos fretes e saídas

- Cada frete salvo recebe um código interno `V` e um ID comercial `FV` gerados na mesma sequência numérica, sem referência ao ano. Por exemplo, `V11` e `FV000000011`.
- A sequência é global e não reinicia quando muda o ciclo, a saída ou o ano. A numeração é reservada durante a transação do primeiro salvamento. Uma prévia exibida durante o preenchimento pode mudar caso outro frete seja salvo antes.
- Os identificadores de fretes históricos não são alterados automaticamente. A reserva verifica os códigos presentes na base.
- A numeração exibida das saídas (`Saída 01`, `Saída 02`...) acompanha a ordem de cadastro por `id_saida` dentro do ciclo e não muda quando a data da saída é corrigida. O `id_saida` é a chave interna persistida no banco.
- Cada frete pode indicar a saída em que foi coletado. Uma saída pode atender vários fretes; cada frete mantém carga, cliente, coleta, entrega, documentos e negociação próprios.
- A identificação da saída de coleta não transfere o frete para outro ciclo nem adiciona KM ao cadastro comercial.

## RN-03 — Negociação e recebimentos

- Valor divulgado e valor negociado são informados manualmente por frete.
- Adiantamento e saldo **previstos** derivam de valores/percentuais negociados; não comprovam pagamento.
- Recebimentos **efetivos** são registrados em `recebimentos_frete`, com data e valor. Cancelamentos exigem motivo e não excluem o histórico.
- Saldo a receber é apurado a partir do valor negociado menos os recebimentos confirmados. Excedentes são identificados separadamente; não há compensação automática entre fretes.
- Financeiro legado ambíguo não é replicado para vários fretes como se fosse receita individual.
- Um recebimento conjunto pertence a um contratante. Distribua o valor entre os fretes desse contratante e confira a soma antes de confirmar. O caixa registra uma entrada e a composição detalha o valor atribuído a cada frete. O comprovante opcional acompanha o conjunto. A correção por cancelamento do grupo preserva o histórico.

## RN-04 — Saídas e quilometragem planejada

- A Etapa 2 contém o planejamento das **saídas operacionais**, tanto para individual quanto para ciclo. Cada saída começa na base e termina ao retornar à base, mesmo quando uma operação exige várias saídas em dias distintos.
- O KM planejado da saída é composto por **saída/entre coletas + rota principal + retorno à base**. Se houver trechos detalhados cadastrados, sua soma prevalece sobre o KM manual daquela saída; os dois valores nunca são somados entre si.
- Fretes simultâneos não multiplicam o mesmo deslocamento. O total da operação é a soma das saídas vinculadas ao ciclo.
- O retorno sem frete adicional pertence à operação. Uma nova saída pode ser incluída para complementar a carga ou executar entregas posteriores.

## RN-05 — Odômetros

- Odômetro inicial: leitura ao sair da base. Odômetro final: leitura ao retornar à base. A diferença representa o KM real daquela saída.
- Enquanto não houver retorno, o odômetro final pode permanecer não informado; o sistema não deve apresentar quilometragem desconhecida como medição zero.
- Intervalos sobrepostos ou invertidos no mesmo veículo exigem correção antes do fechamento consolidado confiável.
- O odômetro do **abastecimento**, registrado na Etapa 7, representa a leitura no posto. Não acrescenta quilômetros à saída e não substitui o odômetro de partida/chegada.
- Campos históricos de quilometragem são preservados para consultas de registros anteriores. Novas operações utilizam o controle por saídas.

## RN-06 — Despesas e abastecimentos

- A Etapa 7 concentra o formulário de despesas. O destino pode ser **frete** (custo exclusivo), **ciclo** (custo compartilhado) ou **veículo** (gasto ainda não atribuído).
- Despesas de ciclo entram uma única vez no fechamento consolidado e não geram lucro líquido individual por frete.
- Diesel e ARLA são registrados como uma única despesa financeira, com litros, preço, data e odômetro no posto. O histórico de `abastecimentos` referencia o mesmo gasto, sem duplicação na DRE.
- Compras de combustível e estimativa de consumo por KM são informações distintas. Parâmetros referenciais de consumo não criam custo adicional.
- Cancelamentos mantêm o histórico. Despesas semelhantes devem ser conferidas antes de confirmar que se referem a comprovantes diferentes.
- A edição mantém a despesa e seu destino. Quando o custo do veículo já está atribuído, a origem e o destino recebem a correção na mesma transação.
- Ao corrigir Diesel ou ARLA, atualizamos o abastecimento. Ao mudar para outra categoria, cancelamos o histórico de combustível daquele item. Se o item voltar a ser combustível, reativamos o mesmo abastecimento.
- Correções de descrição ou odômetro preservam o total registrado no comprovante, inclusive em despesas antigas com arredondamento diferente.
- Cada edição de uma despesa salva guarda os valores anteriores e atuais. No rascunho, a edição substitui o item antes da publicação.

## RN-07 — Despesa provisória e atribuição

Despesas vinculadas inicialmente ao veículo ficam fora do resultado de frete/ciclo enquanto estiverem pendentes. A atribuição posterior exige destino compatível, evita duplicar o gasto financeiro e registra o evento. Estornos preservam justificativa e devolvem a origem ao estado pendente, sem deixar valor contabilizado no destino.

## RN-08 — Fechamento gerencial

A Etapa 8 consolida **receitas negociadas, recebimentos confirmados, despesas e KM** a partir dos cadastros anteriores. Não é uma segunda etapa de entrada de quilômetros ou odômetros. O resultado por ciclo pode ser apurado; a receita individual de um frete que compartilha custos não é apresentada como lucro líquido individual.

Os indicadores de margem dependem de receita positiva e dados financeiros suficientemente determinados. As despesas pendentes de veículo não são incluídas nos totais operacionais até sua atribuição.

## RN-09 — Relatórios e exportações

A etapa 9 carrega a aba escolhida e mantém filtros independentes para painel, agenda e caixa. A seleção do painel considera o intervalo inclusivo da data de referência do frete. A agenda usa vencimentos. O caixa separa os movimentos pelas datas de recebimento e de cancelamento. Cancelamentos ficam no histórico e são excluídos dos valores ativos.

Na etapa 10, a página limita apenas as linhas visíveis e a escolha da viagem. O Excel e os totais abrangem a seleção filtrada inteira. A exportação da base completa é uma ação separada na etapa 9 e considera o ambiente ativo sem filtros. Os arquivos gerados no ambiente de testes recebem o prefixo `TESTE_`.

Os campos de texto da exportação Excel preservam a descrição digitada, inclusive quando começa por `=`.

## RN-10 — Importação e dados históricos

A importação da planilha disponibiliza prévia e conferência. A gravação automática no banco fica indisponível até definição de critérios e autorização. Dados históricos não são realocados ou reagrupados por semelhança de código, nome ou valor.

## RN-11 — Situações operacionais e parâmetros

A situação de execução da viagem e a situação financeira do frete são independentes: uma entrega concluída pode permanecer com saldo a receber. Os parâmetros de consumo por veículo ficam nos cadastros gerais e podem ser atualizados; são referências gerenciais, não medições diretas de estoque no tanque.

Os [requisitos](requisitos.md) especificam as funcionalidades e o [plano de testes](plano_testes.md) reúne os cenários de verificação do sistema.

Nos relatórios filtrados, o KM físico abrange as operações representadas pelos fretes selecionados. Contamos cada operação uma vez. Um frete em ciclo não recebe parcela da distância compartilhada.

## RN-12 — Ambiente e recuperação

Oficial e Testes têm bases independentes. Uma troca confirmada limpa a ficha da sessão. Um rascunho intencional, uma cópia automática de trabalho e um protocolo de gravação são registros distintos. Após interrupção, consulte o protocolo na mesma conta e base antes de repetir uma ação. Uma operação em conferência continua pendente.

## RN-13 — Roteiro e alertas

O operador escolhe a execução da coleta por frete. Uma troca de motorista ou endereço preserva essa escolha. Contratante, local de coleta e destino são independentes. A confirmação do local sugerido precede o preenchimento da origem. A atualização automática preserva as edições manuais.

A estimativa de trajeto e custo não lança despesas. O roteiro de fretes salvos separa saídas, mantém a precedência entre coleta e entrega e permite revisar a sequência antes do compartilhamento. Ajustes da tela não alteram o frete. As observações de cadastro servem à equipe e ficam fora da mensagem ao motorista.
