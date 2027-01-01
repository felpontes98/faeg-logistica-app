# Plano de testes e critérios de homologação

O plano reúne testes de consistência dos dados, cálculos, acesso e interface. Os cenários abaixo orientam a homologação. Os resultados de cada entrega devem informar a revisão efetivamente testada e os limites do ensaio.

## Testes automatizados disponíveis

Arquivo: [`tests/test_saidas_operacionais.py`](../tests/test_saidas_operacionais.py). Os cenários de persistência utilizam SQLite em memória.

| Código | Cenário | Evidência no código |
| --- | --- | --- |
| TU-01 | Várias saídas no ciclo somadas uma única vez | `test_varias_saidas_na_mesma_operacao_sem_somar_duas_vezes` |
| TU-02 | Trechos prevalecem sobre KM manual da saída | `test_trechos_substituem_plano_manual_sem_dupla_soma` |
| TU-03 | Odômetros ausentes ou sobrepostos não geram KM real falso | `test_odometros_ausentes_ou_sobrepostos_nao_viram_zero` |
| TU-04 | Estimativa de Diesel não cria despesa | `test_estimar_diesel_nao_e_lancamento_financeiro` |
| TU-05 | Datas, odômetros e ciclo inexistente são rejeitados | `test_validacao_datas_odometros_e_estrangeiros` |
| TU-06 | Cadastro de saída não reescreve KM legado | `test_legacy_cycle_fields_remain_unchanged` |

```powershell
python -m pip install -r requirements-dev.txt
python -m pytest -q tests/test_saidas_operacionais.py
```

## Testes de estrutura, rascunhos e fluxo unificado

A suíte `tests/` também inclui verificações da modularização, importação das 11 etapas, geração de relatórios, links e diagramas, salvamento e retomada de rascunhos e persistência de saídas e despesa única por ciclo.

```powershell
python -m pytest -q tests
```

## Matriz de integração e critérios de aceite

| Código | Requisitos | Cenário / resultado esperado | Evidência a registrar |
| --- | --- | --- | --- |
| TI-01 | RF-01–04, RF-48 | Salvar rascunho incompleto, conferir sua exclusão da DRE, retomar, concluir e reabrir o frete com cliente, veículo, documentos e negociação preservados | Capturas e identificadores de teste |
| TI-02 | RF-03, RF-13–19, RF-41 | Criar ciclo com três fretes de clientes distintos. Conferir receitas, recebimentos, DRE e prévia do ciclo na etapa 8 | Extrato financeiro do ciclo |
| TI-03 | RF-14, RF-22–28, RF-30–32 | Registrar custo compartilhado e custo direto semelhante. Conferir alertas, histórico, contagem e margem com e sem receita confiável | Demonstrativo e possíveis duplicidades |
| TI-04 | RF-08–10, RF-20 | Registrar Diesel e ARLA, conferir o campo de odômetro no formulário e o histórico sem novo custo na DRE | Histórico e resultado |
| TI-05 | RF-25–26, RF-33 | Conferir indício de repetição entre frete e ciclo na atribuição. Atribuir, estornar e verificar a trilha e o destino ativo único | Eventos de auditoria |
| TI-06 | RF-05–07, RF-34, RF-37–40, RF-42–45, RF-49, RF-51 | Comparar uma operação sem saídas e duas com saídas individuais ou em ciclo. Conferir componentes, totais, odômetros e preservação do legado na etapa 2. Verificar o fechamento consolidado na etapa 8 sem repetir a entrada | Etapas 2 e 8 e saídas salvas |
| TI-07 | RF-43–44 | Somar trechos uma vez; manter o KM real indisponível com intervalos sobrepostos ou incompletos | Comparação com odômetros |
| TI-08 | RF-46, RF-50 | Definir parâmetros do veículo na etapa 11 e estimar consumo sem alterar o custo contabilizado | Painel de consumo e DRE |
| TI-09 | RF-11, RF-21, RF-29, RF-47 | Conferir totais, despesas comuns e diretas, saídas, trechos e fechamento no Excel completo da etapa 9 e conferir o recorte da etapa 10 | Arquivos de teste |
| TI-10 | RF-12 | Prévia de Excel funciona; gravação no banco permanece bloqueada | Captura/relatório de prévia |
| TI-11 | RF-35–36 | Tentar IDs repetidos, ciclo ambíguo e troca de veículo com abastecimento | Mensagens e registros preservados |
| TI-12 | RI-01–06 | Revisar permissões, restauração do backup e dados pessoais | Plano de segurança e ata de aceite |
| TI-13 | RF-52–53 | Registrar dois fretes na mesma saída e outros em uma segunda saída do mesmo ciclo; verificar IDs automáticos e KM físico não duplicado | Teste de vínculos e conferência de KM |
| TI-14 | RF-52–53 | Impedir vínculo de frete a saída de outro ciclo ou veículo; preservar identificadores anteriores | Testes de integridade e histórico |
| TI-15 | RF-54 | Editar um custo, conferir total e histórico, corrigir Diesel e testar estorno após edição de uma despesa atribuída | Etapas 7 a 9 e aba Edicoes_Despesas |
| TI-16 | RF-55 | Após autenticar, trocar de base com confirmação e verificar que a ficha e os dados da origem não aparecem no destino. Recusar conta sem acesso. | Base e versão em cada sessão |
| TI-17 | RF-56 | Escolher uma filial como destino e manter a matriz como contratante. Trocar a coleta e preservar o texto editado. | Ficha fictícia e endereços conferidos |
| TI-18 | RF-57 | Alternar a unidade do peso e conferir as mensagens para janela incompleta ou horários incompatíveis. | Cálculo e avisos observados |
| TI-19 | RF-58 | Usar duas sessões isoladas, provocar edição concorrente e interrupção. Conferir o resultado antes de repetir a ação. | Protocolo e contagem final |
| TI-20 | RF-59 | Distribuir R$ 500 entre dois fretes de R$ 300 e R$ 200. Recusar duplicação e contratantes diferentes. Conferir a entrada única no caixa. | Comprovante fictício e saldos |
| TI-21 | RF-60 | Retomar uma ficha em outra sessão e abrir um modelo sem reaproveitar documentos ou pagamentos. | Cópia recuperada e nova ficha |
| TI-22 | RF-61 | Usar cobrança e recebimento em meses distintos. Conferir a agenda, o caixa, o filtro de datas inclusivas e os arquivos. | PDF e planilha fictícios |
| TI-23 | RF-62 | Separar saídas de um ciclo, revisar a ordem e simular indisponibilidade do mapa. Conferir os links sem enviar mensagens. | Paradas e prévia fictícia |
| TI-24 | RF-63 | Selecionar cadastros com e sem nota. Conferir o alerta e a ausência da anotação na mensagem. | Alerta e prévia |
| TI-25 | RF-64 | Conferir login, ambiente, menu, alertas e 11 etapas em 390 e 1.366 px. Registrar o aceite em Android separadamente. | Tema, largura e dispositivo |
| TI-26 | RF-65 | Usar mais de 50 fretes, trocar página, alternar abas e filtrar novamente. Comparar totais, células e PDFs com a versão anterior. Medir até o controle final aparecer. | Tempos por tela e equivalência dos arquivos |

### Processo de execução

1. Criar dados **fictícios** em PostgreSQL isolado. Se for utilizada uma branch clonada de produção, remover ou anonimizar os registros antes de liberar acesso; não usar dados pessoais reais em issues ou relatórios públicos.
2. Registrar ambiente, versão/commit, data, responsável, entrada, resultado esperado, resultado observado e evidências sanitizadas.
3. Distinguir falha do código, regra em validação e divergência de dados legados; não corrigir histórico automaticamente.
4. Executar restauração de backup de ensaio antes de aceitar uma migração de produção.
5. Formalizar aprovação operacional pela FAEG e revisão técnica pelos desenvolvedores.

**Critério de aceite:** registrar resultado, responsável e eventuais ajustes para os cenários críticos, garantindo rastreabilidade das alterações.


### Conferências de regressão

1. Salvar dois fretes com negociação histórica compartilhada e conferir que a receita só entra após individualização expressa.
2. Comparar uma saída individual de 120 km no fechamento, relatório, BI e Excel.
3. Conferir uma despesa de ciclo no rascunho e após o salvamento.
4. Registrar o pagamento integral e verificar os filtros financeiro e operacional.
5. Cancelar Diesel do frete e conferir motivo, resultado ativo e medição no histórico.

### Medição de Consultas e Relatórios

Use o mesmo ambiente de testes, filtros, volume de dados e largura por comparação. Registre a primeira carga, as repetições, falhas e retentativas. Alterne as etapas 9 e 10 pelo rodapé. Conte até aparecer **Usar como modelo** em uma consulta com resultados e **Exportação separada · base completa** em Relatórios. Registre as amostras e a mediana de ao menos três aberturas concluídas por tela.

Cronometre a geração de arquivos separadamente. Compare os valores das células das planilhas e o conteúdo dos PDFs. Separe processamento local, tempo no navegador, largura simulada e [teste em Android](../android/README.md). Um ensaio em tela estreita não comprova a experiência no dispositivo físico.
