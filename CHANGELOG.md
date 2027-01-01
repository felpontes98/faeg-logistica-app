# Histórico de alterações

Este arquivo registra as principais entregas funcionais e técnicas do Sistema Web FAEG. Alterações pontuais e seus responsáveis permanecem disponíveis no histórico de commits do Git.

## v1.3.10 — Mapa direto no roteiro e troca de ambiente legível

- Ao abrir o roteiro, exibir o mapa e as paradas da saída do frete escolhido. Um seletor compacto permite mudar de saída sem listar os endereços das demais.
- Perfil, pendências e edição ficam em Ajustar roteiro. Uma falha do mapa permite nova tentativa, mantendo disponíveis os links válidos do Google Maps.
- Botão Trocar ambiente com contraste em repouso, foco e abertura. Sem alterações no banco ou no instalador Android.

## v1.3.9 — Roteiro do motorista e avisos internos

- Frete salvo ou ciclo por saída, Google Maps e prévia do WhatsApp com compartilhamento manual.
- Um instalador Android para os dois ambientes. Troca confirmada com limpeza da ficha e nova validação de acesso.
- V025 com cinco campos de observações opcionais e avisos ao selecionar os cadastros. O aplicativo verifica o esquema antes de operar.

## v1.3.8 — Planejamento, mapas e recuperação de gravações

- Mapas de fretes e saídas nas etapas 2 e 10 com localização sob demanda, revisão de endereços, comparação de caminhos e estimativas por trecho.

- Datas operacionais e emissão de relatórios pelo horário de Brasília.
- Minhas gravações no painel, com consulta por protocolo e conta em outra sessão.
- Liberação manual do novo banco com conferência de conexão, papel restrito e backup informado, sem calendário automático.
- Ensaio da V024, retomada de fichas e recuperação de pagamentos após interrupção do processo no PostgreSQL local com TLS.
- Abertura protegida por conferência de permissões efetivas, índice por titular e restrição de situação da V024.
- Horários separados da leitura de fretes e da consulta de gravações, avisos de indisponibilidade e cópia do protocolo curto.

- Painel de saídas abertas, possíveis conflitos de escala, paradas sem data e revisão das janelas.
- Indicadores de operação e recebimentos em duas colunas no celular de 390 px, com palavras inteiras e a mesma fonte do painel.
- Caixa por data do movimento, com composição de recebimentos conjuntos, cancelamentos e PDF e Excel da seleção.
- Simulação manual de frete e encaixes por saída, limites de carga e atendimento, referência da sessão e preenchimento opcional de km.
- Nova ficha a partir de um modelo sem herdar o financeiro, os documentos ou a execução da coleta.
- Números de cadastro para distinguir homônimos e avisos de acesso incompleto.

## v1.3.7 — Painel e recuperação da ficha

- Agenda operacional, lembretes financeiros e cópias pessoais da ficha pela V023.
- Códigos de viagem e frete identificados como provisórios antes do primeiro salvamento.

## v1.3.6 — Agenda de recebimentos e relatórios

- Agenda por vencimento, com pagamentos parciais, valores sem data e parcelas a conferir.
- Períodos por operação, coleta ou entrega nas etapas 9 e 10, com datas inclusivas.
- PDF e Excel da agenda, painel com PDF e Excel filtrados e consulta com Excel da seleção. Geração da base completa em ação separada na etapa 9.
- Sem alteração no esquema de dados.

## v1.3.0 — Acesso individual com Google

- Entrada com Google para contas autorizadas, além da restrição de acesso do Streamlit. O aplicativo verifica a identidade antes de carregar as fichas.
- Tela de login para computador e celular, ajuda de acesso, conta conectada no menu e confirmação de saída. Ao usar a ficha nos dez minutos finais da sessão, o sistema avisa que é hora de salvar.
- Exige [configuração privada do provedor](docs/acesso_google.md) antes da implantação. Sem migração do banco ou novo APK.

## v1.2.0 — Acesso pelo celular e aplicativo Android

- Adaptação das 11 etapas ao toque, com menu retrátil, indicação de progresso, campos e botões maiores e teclados sugeridos conforme o campo. A apresentação do desktop foi preservada.
- Abas de Relatórios e Cadastros em linhas, horários de coleta e entrega lado a lado quando houver espaço e aviso de perda de conexão sem reenvio automático.
- Aplicativo Android 8 ou superior integrado ao mesmo endereço restrito. O navegador do aparelho conduz o login e os downloads. A instalação do APK não concede acesso ao sistema.
- Sem mudanças nas regras de negócio, no modelo de dados ou nos formatos de exportação.

## v1.1.0 — Formatação automática nos cadastros e fretes

- Ao sair do campo, telefone com DDD, CPF, CNPJ numérico ou alfanumérico, CEP, UF e placas recebem o formato brasileiro. Contatos com nomes ou ramais e documentos incompletos permanecem editáveis.
- Datas e horários aceitam colagem compacta. Valores em reais, percentuais, volumes, peso, consumo e distâncias recebem a apresentação brasileira ao sair do campo. A edição continua numérica.
- Na colagem de números, prefira `1250` ou `1.250,00`. Para peso e preço por litro, use `1,250` para indicar uma fração. Uma entrada ambígua como `1.250` preserva o valor anterior e exibe um aviso.
- Apresentação padronizada em indicadores, tabelas e relatórios. A planilha continua com valores numéricos. A formatação não valida documentos nem salva fichas. Sem migração ou conversão em massa.

## 2026-12-29 — Tipografia e acabamento da interface

- Montserrat incorporada ao aplicativo. Rótulos, valores, títulos e textos de apoio mais compactos nas 11 etapas.
- Menu com ícones por etapa, foco de teclado visível e indicação do frete e da etapa atual.
- Campos alinhados, resumo da rota, botões de edição e exclusão identificados e indicadores financeiros ajustados para telas estreitas.
- Mantidas as regras de preenchimento, confirmação e cálculo. Sem migração de dados.

## 2026-12-29 — Preenchimento e conferência de fretes

- Contratante, coleta confirmada e filial de entrega independentes. Sugestões de rota e CEP respeitam a edição manual.
- Peso total e unitário, horários, execução da coleta por frete e conferência de recebimentos e cadastros.
- Melhorias de foco, contraste, indicadores, filtros, margem por cliente e paginação do PDF.
- A abertura confere o esquema. Aplicar [V018 e V019](docs/V018_plano.md) antes da atualização.

## 2026-11-26 — Edição de despesas

- Incluímos a edição de despesas no rascunho, no frete, no ciclo e no veículo. Cada correção de uma despesa salva fica disponível na Etapa 7 e na exportação Excel.
- A correção de combustível atualiza o abastecimento vinculado. Quando o veículo já tem uma atribuição, atualizamos também o custo no destino.
- Alinhamos os finais de linha do Git ao padrão LF do projeto, inclusive no Windows.
- Atualizamos a geração das datas de criação e alteração em UTC, mantendo o formato das colunas existentes.
- Concentramos as regras vigentes nos documentos de arquitetura e de negócio.

## 2026-11-26 — Fechamento e rastreabilidade

- Unificamos a leitura de KM nas consultas e nos relatórios e incluímos a estimativa de Diesel no fechamento.
- Separamos os filtros operacionais e financeiros, preservamos despesas canceladas e passamos a exigir confirmação para individualizar negociações históricas compartilhadas.
- Ajustamos a prévia do ciclo e a publicação das saídas provisórias. Incluímos Van e HR no cadastro da frota.

## 2026-11-26 — Identificação automática e vínculos de coleta

- Numeração automática global dos fretes, com código interno `V` e ID comercial `FV` sem referência ao ano.
- Seleção da saída de coleta no cadastro de cada frete, permitindo vários fretes na mesma saída do ciclo.
- Verificação de compatibilidade do ciclo e do veículo no vínculo, com preservação dos códigos históricos.
- Inclusão do vínculo nas consultas e exportações, sem repetir quilômetros nem despesas.
- Atualização dos diagramas, requisitos e testes de identificação e vínculo.

## 2026-11-25 — Fluxo operacional e persistência parcial

- Saídas, quilômetros planejados e odômetros da operação concentrados na Etapa 2; fechamento consolidado na Etapa 8.
- Componentes de KM por saída: deslocamento entre coletas, rota principal e retorno à base.
- Salvamento e retomada de rascunhos sem incorporar registros incompletos ao resultado financeiro.
- Parâmetros referenciais de consumo vinculados aos cadastros dos veículos.
- Atualização da documentação, dos diagramas e dos cenários automatizados.

## 2026-11-24 — Arquitetura modular e controle de saídas

- Modularização das 11 etapas, com `app.py` como ponto de entrada e serviços compartilhados em `faeg_app/` e `database/`.
- Registro de saídas e trechos físicos associados às operações, com consolidação de quilômetros e controle de leituras.
- Estimativa de consumo apresentada separadamente dos lançamentos financeiros de combustível.
- Organização de documentação, modelagem de dados, decisões de arquitetura e execução de testes em CI.
- Atualização da política de licenciamento para novas contribuições, preservando as versões anteriormente disponibilizadas sob MIT.

## 2026 — Construção do MVP

- Evolução da planilha operacional para uma aplicação Streamlit com persistência PostgreSQL.
- Cadastros de frota, motoristas, clientes, locais e fornecedores.
- Gestão de fretes individuais e ciclos, negociações, pagamentos, despesas e abastecimentos.
- Consultas, relatórios, exportações e mecanismos de prevenção de lançamentos duplicados.

O detalhamento histórico está disponível nas [reuniões](docs/reunioes/) e no histórico do repositório.
