# Guia de preenchimento operacional

A aplicação mantém 11 etapas, com cadastro de informações operacionais e comerciais antes do fechamento. Cada quilômetro, odômetro ou despesa possui um local de registro.

## Rotina da v1.3.12

Entre pelo Streamlit privado e pela conta Google autorizada. Selecione **Operação oficial** para os lançamentos reais ou **Ambiente de testes** para experimentar. Confira a base abaixo do logo. Em Testes, a faixa é amarela. Use o seletor de aparência para acompanhar o sistema ou fixar o tema claro ou escuro.

Guarde a ficha na base de origem antes de usar **Trocar ambiente**. Confira o destino e confirme a troca. A nova base abre com a ficha limpa e a conta é revalidada. Uma sessão válida dispensa novo login.

### Revisar a operação

No painel, escolha a pendência e abra a etapa indicada. As saídas físicas aparecem uma vez mesmo quando vários fretes usam a mesma van. A escala sinaliza datas em comum para o mesmo veículo ou motorista. Confira os horários antes de reagendar. Uma saída sem fim é considerada até hoje ou, se futura, na data de partida. Para verificar o registro, procure o mesmo número de saída na etapa 2.

As paradas sem data são de coleta ou entrega. As parcelas sem vencimento ficam na agenda financeira. A revisão de janelas inclui entrega planejada fora da faixa, janela inválida, já vencida ou com até uma hora restante. É um aviso para conferência. A tela não acompanha o tráfego.

### Aproveitar um frete anterior

Na etapa 10, selecione a viagem e clique em **Usar como modelo**. Conclua a edição ou guarde o rascunho aberto antes da troca. O sistema consulta os cadastros atuais e prepara uma nova ficha individual, com a data de hoje e a numeração provisória. Confira motorista, veículo, material, peso total, volumes, prazo e destino. Confirme a sugestão de coleta na etapa 3 ou selecione outro local na etapa 5. Escolha novamente quem executará a coleta. Os documentos, preços, pagamentos, comprovantes, ciclo, saídas e despesas do frete anterior permanecem na origem.

Use os números de cadastro para distinguir empresas e locais de nomes semelhantes. Compare a portaria, o número, a restrição e o acesso de carga. Na etapa 11, a lista de pendências indica campos para revisar. Um número no endereço é apenas um indício e o CEP não identifica a entrada.

### Planejar o trajeto da ficha na etapa 2

1. Escolha o veículo na etapa 1 e confira os locais nas etapas 5 e 6. Volte à etapa 2, abra **Roteiro e custos**, ative **Habilitar roteiro** e selecione **Mapa da ficha**.
2. Confira os endereços atuais. Para uma saída compartilhada, selecione as paradas pendentes da saída e revise a ordem. A coleta precisa vir antes da entrega de cada pedido ainda em solo. As entregas concluídas e coletas realizadas ficam fora dessa opção. Saídas distintas do mesmo ciclo continuam separadas.
3. Ajuste a partida e o retorno se necessário. Deixe nos campos somente logradouro, número, bairro, município, UF e CEP. Não informe nomes, documentos, telefones, carga ou valores. **Localizar paradas** consulta o Geoapify. Escolha o resultado correto e confira o número, principalmente quando só foi localizada a rua.
4. Selecione um perfil compatível com o veículo, confira os pontos e use **Traçar e comparar**. O serviço usa coordenadas e perfil de veículo. Alterne entre os caminhos diferentes encontrados pelos critérios de equilíbrio, distância e manobras. O número no mapa corresponde à ordem de atendimento.
5. As durações são estimativas de direção. Confira restrições reais da via e do veículo, acessos, pedágios, janelas, pausas e atendimento. Um trajeto consultado hoje não comprova o caminho percorrido no passado. O mapa é uma referência da sessão. Ele não substitui os km oficiais nem grava alterações na ficha.

### Enviar o roteiro de um frete salvo

1. Na ficha salva, use **Ver roteiro do motorista** na etapa 2 ou ative **Roteiro do motorista** na etapa 10. Selecione um frete válido e escolha **Só este frete** ou **Ciclo completo**.
2. O mapa abre na saída do frete de referência. Se o ciclo tiver vários grupos, confira a saída, a data, o motorista e o veículo. Cada grupo tem o próprio roteiro. Ao abrir ou trocar a seleção, o serviço de mapas pode receber endereços, coordenadas e o perfil do veículo para a estimativa.
3. Em **Ajustar roteiro**, revise o perfil, as paradas e a ordem. Use **Somente pendências** quando houver atendimentos concluídos. Confira os endereços editados e clique em **Ver mapa**. As mudanças ficam na tela e preservam a ficha salva.
4. Confira todos os trechos. O Google Maps recalcula o caminho entre os pontos. Valide os acessos e as restrições do veículo. Em **Prévia do WhatsApp**, leia a mensagem, confirme as paradas e abra o WhatsApp. Escolha o destinatário e envie manualmente. Em Testes, limite o compartilhamento a dados fictícios e destinatários de teste autorizados.
5. Desative **Roteiro do motorista** para voltar aos filtros da etapa 10.

### Simular custos e prazos

1. Escolha o veículo na etapa 1. Na etapa 2, abra **Roteiro e custos**, ative **Habilitar roteiro** e escolha **Custos e prazos**. Selecione frete isolado, encaixe com carga a bordo ou, quando houver outros pedidos pendentes na saída selecionada, encaixe na saída vinculada.
2. Informe partida, eventual retorno, consumo, preço do diesel, desgaste sem combustível, custo do tempo e extras do pedido. Os custos opcionais zerados ficam fora do cálculo. Revise os limites de peso e volume e confirme apenas as paradas que o veículo executará.
3. Confira a sequência das paradas restantes. Use as travas para impedir uma inserção antes das primeiras paradas. O cálculo mantém a ordem informada, respeita coletas realizadas, considera espera pelo início do atendimento e inclui a duração do serviço. A janela limita o início do atendimento. Cadastre as datas das etapas 5 e 6 para viagens em mais de um dia. O sistema pede confirmação de horários sem faixa diária clara.
4. Informe km, minutos e pedágio de cada ligação necessária. Os tempos incluem pausas no trajeto. As distâncias são manuais. Use a consulta de mapa em separado para conferir as estimativas. As alternativas incompletas ou incompatíveis aparecem com o motivo. Entre as válidas, o menor custo vem primeiro.
5. Compare o custo do plano atual e do plano com o pedido, mantendo a mesma posição de partida. A contribuição estimada é a oferta menos o custo adicional. No frete isolado, o custo inicial da comparação é zero. Uma saída compartilhada entra uma única vez e não gera distribuição financeira automática.
6. **Usar no planejamento** confirma uma referência da sessão. Nas etapas 4 e 8, confira o valor, o percurso e os horários. O valor negociado da ficha, quando informado, tem preferência sobre a oferta simulada. A troca de carga, veículo, janela ou local exige novo cálculo. Ao trocar de ficha ou encerrar a sessão, a referência é descartada.
7. Para uma primeira saída de frete isolado, volte ao formulário da etapa 2 e use **Preencher km do plano** com os três campos zerados. Confira o resultado. Só **Salvar esta saída** registra o percurso. Valores manuais, odômetros, lançamentos financeiros e trechos históricos não são substituídos pelo simulador. Compare km reais apenas para uma saída inteira com leituras válidas. Confira despesas no fechamento do frete ou do ciclo conforme o alcance da rota.

### Registrar um pagamento de vários fretes

Na etapa 4, selecione o contratante, o pagamento e os fretes correspondentes. Informe o total recebido e confira a distribuição por frete antes de confirmar. Um único comprovante pode acompanhar o conjunto em PDF, JPG ou PNG de até 5 MB. Para revisar, abra **Pagamentos conjuntos e comprovantes**. A correção por cancelamento do recebimento inteiro afeta todas as parcelas do conjunto.

### Consultar e exportar

- Na etapa 10, filtre por período, dados da viagem e situação. A partir de 51 fretes, escolha a página para consultar ou editar. Alterar o filtro volta à primeira página. Para ordenar toda a lista, selecione a opção com todos os fretes. **Excel da seleção** e totais incluem todas as páginas do filtro atual.
- Na etapa 9, alterne entre **Viagem ativa**, **Painel Geral**, **Fechamento por ciclo**, **Conferência financeira**, **Agenda de recebimentos** e **Caixa**. Cada aba carrega ao abrir. Os filtros do painel, da agenda e do caixa são independentes e permanecem ao alternar as abas. Use **Atualizar dados** para conferir lançamentos recentes.
- A agenda usa o vencimento e desconta os pagamentos ativos. Confira **Sem data** e **Conferir parcela** antes de interpretar atrasos. O painel considera as movimentações dos fretes selecionados. Use os botões de PDF e Excel do recorte desejado.
- Para incluir toda a base ativa, abra **Exportação separada · base completa** e escolha **Preparar base completa**. Guarde o arquivo em local autorizado. A exportação é um relatório e não substitui o backup.

### Conferir o caixa

Na etapa 9, **Caixa** usa a data do recebimento e, separadamente, a data de cancelamento. **Painel Geral** filtra os fretes pela data escolhida. **Agenda de recebimentos** acompanha vencimentos. Um frete de dezembro recebido em janeiro entra no caixa de janeiro.

Um pagamento conjunto de R$ 500 repartido em R$ 300 e R$ 200 gera uma entrada, com as duas parcelas na composição. Para Pix antigos com total declarado, a conciliação usa contratante, data e referência normalizada e soma os valores efetivamente registrados. Cancelar a viagem preserva o recebimento. Cancelar o registro gera um movimento separado na data do cancelamento. A devolução bancária requer comprovante próprio. Casos divergentes ficam sinalizados e fora do total até revisão. Consulte também **Sem data**. O PDF e o Excel do caixa seguem a seleção atual.

## Conferência após interrupção

Se a conexão cair ao salvar, não envie o comando novamente. Na mesma aba, use **Consultar resultado da gravação**. Se já fechou a aba, abra o **Painel inicial** com a mesma conta no computador ou celular. Em **Minhas gravações**, confira o horário de Brasília, a operação e o protocolo. Para um item mais antigo, use **Consultar protocolo**. O controle de cópia do bloco de código leva apenas os dez caracteres do protocolo. Ele aparece na tentativa pendente, no registro mais recente e no resultado da busca. Para copiar outro protocolo, consulte-o pelo código.

O horário de atualização dos fretes e saldos indica quando os dados foram carregados. A consulta do histórico de gravações tem horário próprio. Ambos usam Brasília. Após uma alteração em outro dispositivo, use **Atualizar painel**. Se a consulta estiver indisponível, não interprete o aviso como ausência de lançamento.

Uma tentativa **Confirmada** foi gravada. Consulte a situação atual do frete antes de fazer novas alterações. Se estiver **Desfeita**, confira se outra tentativa foi confirmada. Se estiver **Em conferência**, atualize o painel. Quem iniciou a operação deve conferir o histórico, o horário, o protocolo e, quando houver, o comprovante. Se persistir dúvida, manter a operação pendente e encaminhar os dados mínimos ao responsável pela operação ou ao financeiro para pagamentos, despesas e respectivos cancelamentos. Registrar o que foi verificado antes de uma nova tentativa. Essa orientação não concede permissão de ajuste ou aprovação. Retomar o preenchimento da ficha não repete um Pix.

## Atalhos e conferência

- Em Cadastros, informe o CEP e saia do campo. A consulta envia apenas os oito dígitos ao [ViaCEP](https://viacep.com.br/). Se necessário, complete manualmente. Confira o número e o complemento antes de salvar.
- Mantenha a matriz como contratante quando ela fez o pedido. Confirme o local sugerido ou escolha a coleta. Selecione a filial na entrega. Ao trocar o local, confira a cidade e a UF. Preserve o texto manual ou aceite a nova sugestão.
- Em Frete e Docs, confira se o peso representa um volume ou a carga total. Se adiar a seleção de saída, faça o vínculo quando souber qual saída utilizar.
- Escolha a execução da coleta em cada frete, independentemente do motorista e do local. Preencha os dois limites da janela de entrega somente se ela foi contratada. Registre o horário real após o evento.
- Confira o frete ativo antes de registrar um recebimento. Após uma falha de conexão, confira os lançamentos antes de repetir. O painel filtrado e o PDF consolidado usam o mesmo recorte. O Excel da base completa inclui também os demais registros.

## Sequência de preenchimento

| Etapa | Informações |
| --- | --- |
| **1 — Frota** | Operação individual ou ciclo, motorista e veículo |
| **2 — Frete e documentos** | Dados do frete, carga, documentos fiscais, saídas operacionais, KM planejado e odômetros |
| **3 — Cliente** | Contratante |
| **4 — Negociação** | Valores negociados, parcelas previstas e recebimentos confirmados |
| **5 — Coleta** | Local e horários de coleta |
| **6 — Entrega** | Local e horários de entrega |
| **7 — Despesas** | Combustível, pedágios, alimentação e demais custos por frete, ciclo ou veículo |
| **8 — Fechamento** | Totais, indicadores, situação operacional e conferência do frete |
| **9 — Relatórios** | Indicadores, demonstrativos e exportação |
| **10 — Consultas** | Pesquisa e histórico das operações |
| **11 — Cadastros** | Motoristas, veículos, clientes, locais, fornecedores, consumo de referência e observações |

Em **Cadastros Gerais**, use as observações para instruções internas, como uma entrada de carga diferente da portaria. O alerta aparece ao selecionar um cadastro com anotação. As notas ficam fora da mensagem ao motorista. Não inclua senhas ou dados pessoais desnecessários.

## Saídas e quilometragem — Etapa 2

Cada saída representa um deslocamento da base até o retorno à base. O mesmo cadastro atende a operações individuais e ciclos com vários fretes.

1. Registrar a finalidade da saída, como *Coletas preparatórias* ou *Entregas e retorno*.
2. Informar data de partida e os três componentes de KM planejado: deslocamento entre coletas, rota principal e retorno à base.
3. Registrar o odômetro inicial na partida.
4. Registrar data de chegada e odômetro final no retorno. O KM real resulta da diferença entre as leituras.
5. Acrescentar outras saídas quando a operação exigir deslocamentos adicionais.

Os trechos compartilhados não são multiplicados pela quantidade de fretes. O KM de uma operação corresponde à soma das saídas válidas.

## Salvamento parcial

A opção **Salvar rascunho / continuar depois** registra informações ainda incompletas, que podem ser recuperadas em **Retomar rascunho**. Rascunhos não compõem o resultado financeiro. O salvamento definitivo estabelece os vínculos com cliente, motorista, veículo, coleta e entrega.

## Despesas e abastecimentos — Etapa 7; consolidação na Etapa 8

O destino da despesa define sua contabilização: **Frete** para gasto exclusivo, **Ciclo** para gasto compartilhado ou **Veículo** para custo provisório ainda não atribuído. O número interno do ciclo é utilizado pela aplicação; o cadastro apresenta sua identificação operacional.

Abastecimentos são registrados na Etapa 7 com data, litros, preço e odômetro no posto. Essa leitura integra o histórico do veículo e não acrescenta quilômetros à operação. O fechamento apresenta os dados consolidados sem duplicar os lançamentos.

Para corrigir uma despesa do frete ou do rascunho, clique em **Editar** na linha. Para uma despesa compartilhada, abra o histórico do ciclo e selecione o lançamento. Para uma despesa do veículo, selecione o item na lista do veículo. Altere os campos e clique em **Salvar alterações**. No rascunho, salve também o rascunho ou o frete para guardar o preenchimento.

Em **Histórico de edições de despesas**, consulte os campos alterados nas últimas 30 edições de despesas salvas. A aba **Edicoes_Despesas** da exportação Excel traz o histórico completo. Para devolver uma despesa atribuída ao veículo, use o estorno.

## Associação de fretes a saídas

1. Informe o nome do ciclo na Etapa 1. O código interno `V` e o ID `FV` são gerados automaticamente no salvamento.
2. Cadastre uma saída na Etapa 2, com datas, veículo e quilômetros. Se ela já existe no ciclo, não crie outra.
3. Em **Saída de coleta deste frete**, escolha a saída correspondente. Preencha os detalhes de carga e os demais dados do frete individualmente.
4. Para outra carga coletada na mesma saída, inicie um novo frete, informe o mesmo nome de ciclo e selecione a saída existente.
5. Abra o frete salvo para alterar seu vínculo ou os detalhes de carga, se necessário. A edição não cria nova saída e não soma KM novamente. As consultas e a exportação incluem a saída de coleta associada.

Os fretes com entrega pendente continuam vinculados ao ciclo original. Não é necessário gerar novo ID para entregas posteriores aproveitando outros percursos.

Na Etapa 4, confirme a individualização quando um ciclo antigo tiver negociação compartilhada. Na Etapa 7, informe o motivo para cancelar uma despesa salva. O Excel conserva a data e o motivo do cancelamento. Na Etapa 8, a estimativa de Diesel usa os parâmetros do veículo e as leituras válidas das saídas salvas.
