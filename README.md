# FAEG — Sistema Web de Gestão Logística

Sistema web de gestão logística da FAEG para planejar viagens, acompanhar fretes e controlar custos e recebimentos. O projeto é independente e evolui de acordo com as necessidades operacionais e financeiras da FAEG.

[**Acessar o sistema**](https://faegsolucoes.streamlit.app/) · [Versão v1.3.12](https://github.com/felpontes98/faeg-logistica-app/releases/tag/v1.3.12) · [Guia de preenchimento](docs/guia_preenchimento_operacional.md) · [Histórico de alterações](CHANGELOG.md)

O acesso ao aplicativo é restrito a pessoas autorizadas. Após o controle do Streamlit, use **Entrar com o Google** com a conta liberada pela FAEG. No menu **Etapas**, confira a conta conectada e salve a ficha antes de sair. Use dados fictícios nos testes e mantenha as credenciais fora do repositório.

## Acesso e ambientes

Na **v1.3.12**, confira no menu a base ativa e a identificação `F03 · v1.3.12 · 548c7681f3ac`. O seletor abaixo da base alterna entre o tema do sistema, claro e escuro. A estampa da FAEG acompanha o fundo da tela.

O site e o [APK único](android/README.md) usam a mesma entrada. Selecione Oficial ou Testes. Para mudar, guarde o preenchimento na base atual e abra **Trocar ambiente**. Ao confirmar o descarte de campos não salvos, o sistema limpa a ficha e revalida o destino. A identificação amarela indica Testes. O login continua válido até a sessão expirar.

## Planejamento e roteiro do motorista

Na etapa 2, abra **Roteiro e custos** e ative **Habilitar roteiro** para comparar trajetos ou simular custos e prazos. Se o frete já estiver salvo, **Ver roteiro do motorista** leva à etapa 10.

Em **10. Consultas Gerais**, habilite **Roteiro do motorista** ou use o atalho na ficha salva da etapa 2. O sistema seleciona a saída do frete de referência. Para ver outra, use **Saída do ciclo**. Ao abrir o roteiro ou trocar a seleção, os endereços, coordenadas e o perfil são usados pelo Geoapify para exibir um mapa estimado. Confira o perfil inicial de caminhão leve em **Ajustar roteiro**. Para endereços digitados manualmente, use **Ver mapa**. Os mapas recentes ficam temporariamente na sessão, separados por ambiente. Revise paradas, partida, retornos, acessos e restrições do veículo. O Google Maps recebe endereços ao abrir os links e pode sugerir outro caminho. O mapa interno usa o Geoapify sob demanda. Trechos longos são encadeados. Confira a prévia antes de abrir o WhatsApp, escolher a conversa e enviar. Se o link for longo, copie o texto inteiro.

Em **11. Cadastros Gerais**, as observações de motoristas, veículos, clientes, locais e fornecedores são opcionais. Os avisos aparecem no uso operacional e ficam fora do roteiro compartilhado e dos arquivos de cadastro. Use apenas informações pertinentes à operação.

Para executar ou implantar esta versão, [configure a entrada pelo Google](docs/acesso_google.md) no ambiente de destino. Sem essa configuração o acesso às fichas permanece bloqueado.

## Uso pelo celular

Abra o mesmo endereço no navegador ou use o [aplicativo Android](android/README.md) da FAEG. Em telas de até 740 px, toque em **Etapas** para navegar. A barra sob o título indica a posição na ficha. Em Relatórios e Cadastros, as abas ficam em linhas. Deslize as tabelas para ver outras colunas.

O uso exige internet. Antes de alternar entre aparelhos, salve o que precisa retomar. Após uma queda de conexão, confira se o registro já foi gravado antes de repetir a ação.

## Datas e confirmação de gravações

O sistema confere as permissões do usuário de banco para consultar e registrar protocolos. O [guia de execução](docs/guia_execucao.md) descreve as validações de acesso e esquema. No painel, confira separadamente o horário da leitura de fretes e o da consulta de protocolos.

As datas operacionais e os relatórios usam o horário de Brasília. O sistema preserva as datas escolhidas manualmente.

Se a conexão cair ao salvar, consulte o resultado na própria aba ou abra **Painel inicial → Minhas gravações** com a mesma conta. Confira a operação, o protocolo e o horário de Brasília. Use **Atualizar painel** para consultar de novo. A lista mostra as dez últimas operações manuais e as pendências da conta neste ambiente. Para localizar uma anterior, informe os dez caracteres em **Consultar protocolo**.

- **Confirmada** indica que o banco gravou a operação. Não a envie de novo. Para ver alterações ou cancelamentos posteriores, abra a consulta do frete.
- **Desfeita** indica que aquela tentativa não foi concluída. Confira o lançamento atual e os demais protocolos antes de tentar novamente.
- **Em conferência** significa que o resultado ainda é incerto. Não repita a operação. Consulte novamente e, se a situação persistir, peça a conferência do histórico ao responsável.

A falta de um protocolo não prova que uma operação falhou. Não há reenvio automático. Uma confirmação não restaura a tela de outra sessão. As cópias automáticas de preenchimento são independentes.

## Painel e recuperação da ficha

O painel inicial mostra coletas e entregas de hoje e pendências de datas anteriores, viagens em transporte e valores em aberto. Use **Atualizar painel** para consultar alterações feitas por outro operador. As 11 etapas continuam no menu lateral.

A opção **Recuperação automática** começa ligada em cada sessão liberada. A recuperação guarda as alterações da ficha de viagem recebidas pelo servidor, inclusive saídas e despesas provisórias já adicionadas. Aguarde a confirmação na lateral antes de fechar a aba. Texto ainda em digitação, cadastros, anexos e operações de recebimento ficam de fora. Desligar a opção pausa novas cópias.

Em uma viagem nova, os números da viagem e do frete são provisórios até o primeiro salvamento. Use os identificadores confirmados na consulta da viagem salva.

Ao voltar com a mesma conta, confira a prévia e escolha **Retomar e revisar**. Só a aba que assumiu a última revisão pode continuar a cópia. Gravar um rascunho manual ou a viagem consome a respectiva cópia. Ela expira após sete dias sem alteração e é removida na próxima gravação automática da conta. É possível descartá-la antes, com confirmação no painel.

## Como o sistema acompanha uma viagem

- **Fretes e ciclos.** Cada frete recebe um código interno `V` e uma identificação comercial `FV`. Vários fretes podem compartilhar uma saída do mesmo ciclo. O fechamento contabiliza uma única vez a distância percorrida e as despesas compartilhadas.
- **Coleta e entrega.** O operador escolhe a execução da coleta por frete e confirma o local sugerido. A matriz pode contratar o serviço e a filial receber a carga. A atualização da rota respeita as edições manuais.
- **Cadastros e endereços.** Os cadastros de clientes e locais permitem preencher o endereço pelo CEP ou digitá-lo manualmente. A consulta ao ViaCEP envia apenas os oito dígitos do CEP.
- **Valores e despesas.** O sistema separa parcelas previstas de recebimentos confirmados e estimativas de consumo de despesas efetivas. O histórico das correções de despesas fica na etapa 7 e na exportação em Excel.
- **Rascunhos e relatórios.** O operador pode retomar uma ficha incompleta antes de incluí-la nos resultados. O painel, o PDF consolidado e o Excel da seleção usam os mesmos filtros. A base completa tem uma ação separada na etapa 9.

## Como consultar e exportar

- Em **9. Relatórios / Exportar**, o sistema carrega a aba escolhida. Ao voltar ao painel, à agenda ou ao caixa, os filtros anteriores continuam disponíveis.
- Em **10. Consultas Gerais**, a tabela exibe até 50 fretes por página. Para ordenar a seleção inteira, escolha **Todos os … fretes** em **Página**. Os totais e o Excel incluem todas as páginas filtradas.
- Na etapa 9, abra **Agenda de recebimentos**. Selecione o contratante, a situação e o período de vencimento. A agenda desconta os pagamentos ativos das previsões da etapa 4 e mostra apenas saldos em aberto. Use **Atualizar dados** para trazer novos lançamentos.
- Uma parcela sem data ou sem previsão aparece em **Sem data**. Se faltar a identificação da parcela paga entre vencimentos diferentes, ou a previsão divergir do contrato, confira o saldo em **Conferir parcela**. O sistema não atribui atraso nesses casos. Use o período **Sem data** com a situação **Todas** para reunir os dois grupos.
- No **Painel Geral** e na etapa 10, escolha a data de operação, coleta ou entrega. Os dois limites do intervalo são incluídos. O resultado considera todas as movimentações dos fretes selecionados, mesmo quando o pagamento ocorreu em outra data. Fretes sem a data escolhida aparecem em **Todo o período** e **Sem data**.
- O PDF e o Excel da agenda consideram apenas as pendências exibidas. Os arquivos do painel e o Excel da consulta seguem os respectivos filtros. Os gastos compartilhados continuam na conferência do ciclo. Para obter todos os cadastros e históricos, abra **Exportação separada · base completa** na etapa 9 e clique em **Preparar base completa**.

## Fluxo do sistema

| Etapa | Função |
| --- | --- |
| 1 — Frota | Identificar a operação, o motorista e o veículo, incluindo Van, HR e tipos históricos |
| 2 — Frete e documentos | Registrar carga, peso por volume ou total, documentos, saídas, quilômetros planejados e odômetros |
| 3 — Cliente | Identificar o contratante do frete |
| 4 — Negociação | Acompanhar valores contratados, parcelas e recebimentos |
| 5 — Coleta | Escolher coleta própria ou de terceiros e conferir local, data e horários |
| 6 — Entrega | Conferir destino, data, horários e janela contratada |
| 7 — Despesas | Registrar e corrigir despesas de frete, ciclo ou veículo, incluindo abastecimentos |
| 8 — Fechamento | Conferir o resultado e atualizar a situação do frete |
| 9 — Relatórios | Analisar indicadores e gerar relatórios |
| 10 — Consultas | Pesquisar registros e consultar o histórico das viagens |
| 11 — Cadastros | Gerenciar motoristas, veículos, clientes, locais, fornecedores e parâmetros de consumo |

As saídas e os odômetros são registrados na **etapa 2**. A **etapa 8** usa essas informações para conferir a quilometragem de cada operação e a situação financeira de cada frete.

## Tecnologias e arquitetura

| Componente | Tecnologia |
| --- | --- |
| Interface | Python e Streamlit |
| Persistência | PostgreSQL (Neon) e SQLAlchemy ORM |
| Tratamento de dados | Pandas e OpenPyXL |
| Relatórios | PDF e Excel |
| Testes | pytest e GitHub Actions |

A aplicação possui 11 módulos de interface em [`faeg_app/pages/`](faeg_app/pages/), serviços compartilhados em [`faeg_app/`](faeg_app/), componentes de operação em [`views/`](views/) e regras de persistência em [`database/`](database/). O modelo de dados contém **23 tabelas ORM**.

## Instalação local

Use Python 3.11 ou superior e uma base PostgreSQL de desenvolvimento. Antes da primeira execução, siga o [guia de execução](docs/guia_execucao.md) para preparar as 23 tabelas e conferir as migrações da [V018](docs/V018_plano.md) à [V025](docs/V025_observacoes.sql). A aplicação interrompe o carregamento se a estrutura for incompatível.

No Windows, abra o PowerShell na raiz do projeto.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

No Linux ou macOS, execute a sequência equivalente na raiz do projeto.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp -n .env.example .env
```

Configure `DATABASE_URL` no arquivo local `.env` com a conexão de desenvolvimento. Prepare o [login Google local](docs/acesso_google.md) e confirme a estrutura do banco seguindo o [guia de execução](docs/guia_execucao.md). Em seguida, inicie o aplicativo.

```shell
python -m streamlit run app.py
```

### Testes automatizados

Instale as dependências de desenvolvimento e execute as verificações. Para usar a mesma base em memória da integração contínua, defina `DATABASE_URL` como `sqlite:///:memory:` no terminal de testes.

```shell
python -m pip install -r requirements-dev.txt
python -m compileall -q app.py faeg_app database views tests
python -m pytest -q tests
```

## Documentação

- [Índice técnico](docs/README.md)
- [Requisitos funcionais](docs/requisitos.md) e [regras de negócio](docs/regras_negocio.md)
- [Arquitetura](docs/arquitetura_aplicacao.md) e [modelo de dados](docs/arquitetura_banco.md)
- [Diagramas](docs/diagramas/README.md)
- [Plano de testes](docs/plano_testes.md) e [histórico de alterações](CHANGELOG.md)
- [Política de segurança](SECURITY.md) e [licenciamento](docs/licenciamento.md)

## Histórico do projeto

O sistema nasceu da planilha de controle de viagens da FAEG. O MVP foi desenvolvido para o Startup Challenge UMC 2026, conforme a [ata de abertura](docs/reunioes/reuniao_01_kickoff.md). Com o encerramento do evento, o desenvolvimento passou a seguir de forma independente, sem vínculo atual com o desafio.

| Versão | Data do código | Marco |
| --- | --- | --- |
| [`v1.3.12`](https://github.com/felpontes98/faeg-logistica-app/releases/tag/v1.3.12) | 01/01/2027 | Série 1.3 consolidada com acesso Google, ambientes separados, recuperação, roteiro, temas e relatórios sob demanda |
| [`v1.2.0`](https://github.com/felpontes98/faeg-logistica-app/releases/tag/v1.2.0) | 29/12/2026 | Interface móvel e aplicativo Android |
| [`v1.1.0`](https://github.com/felpontes98/faeg-logistica-app/releases/tag/v1.1.0) | 29/12/2026 | Formatação automática de cadastros e fretes |
| [`v1.0.0`](https://github.com/felpontes98/faeg-logistica-app/tree/v1.0.0) | 29/12/2026 | Primeira versão independente da FAEG, com melhorias no preenchimento, nas validações, nos relatórios e na interface |
| [`mvp-umc-2026`](https://github.com/felpontes98/faeg-logistica-app/tree/mvp-umc-2026) | 26/11/2026 | Última revisão do MVP registrada em novembro |

## Créditos

- **Felipe Pontes** — desenvolvimento de software.
- **Larissa do Espírito Santo** — desenvolvimento de software.
- **Eduardo Pontes** — definição dos processos operacionais e validação do produto pela FAEG.

## Licenciamento

As contribuições originais posteriores à mudança de política seguem o aviso de [direitos reservados](LICENSE). Os materiais anteriormente disponibilizados sob MIT permanecem sujeitos aos termos daquela licença, disponíveis em [`licenses/`](licenses/). O histórico está documentado em [licenciamento](docs/licenciamento.md).
