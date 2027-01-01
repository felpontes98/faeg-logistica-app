# Histórico de alterações

Este arquivo registra as principais entregas funcionais e técnicas do Sistema Web FAEG. Alterações pontuais e seus responsáveis permanecem disponíveis no histórico de commits do Git.

## v1.3.12 — Consultas, relatórios e aparência

A [release v1.3.12](https://github.com/felpontes98/faeg-logistica-app/releases/tag/v1.3.12) de 01/01/2027 reúne as entregas da série 1.3 desde a [v1.2.0](https://github.com/felpontes98/faeg-logistica-app/compare/v1.2.0...v1.3.12). As entradas abaixo registram a evolução do código. As orientações de instalação atuais estão no [guia de execução](docs/guia_execucao.md).

<details>
<summary>Revisões da aplicação por versão</summary>

| Versão | Última revisão da aplicação nessa versão |
| --- | --- |
| v1.3.12 | [`2e89de2`](https://github.com/felpontes98/faeg-logistica-app/commit/2e89de2812ce43b6904fa892eb59c63c6d7d52cc) |
| v1.3.11 | [`1d3b3d4`](https://github.com/felpontes98/faeg-logistica-app/commit/1d3b3d43f3746d8e05eb8fb40df70c5323b062cd) |
| v1.3.10 | [`03f54a8`](https://github.com/felpontes98/faeg-logistica-app/commit/03f54a81a00f3846567c329705dea492413bba40) |
| v1.3.9 | [`c893bb7`](https://github.com/felpontes98/faeg-logistica-app/commit/c893bb7aeeb23e3fa3a1dedd7a111b74c9d0d148) |
| v1.3.8 | [`8deff16`](https://github.com/felpontes98/faeg-logistica-app/commit/8deff1685614149e43ab6977b06324142d8ea7fd) |
| v1.3.7 | [`4156038`](https://github.com/felpontes98/faeg-logistica-app/commit/41560380c0a049f40faae033dea01f4e2b7a63d4) |
| v1.3.6 | [`d8a8030`](https://github.com/felpontes98/faeg-logistica-app/commit/d8a8030586ebc59dcc094f5df5a0750c2f9ede6b) |
| v1.3.5 | [`4feb5c8`](https://github.com/felpontes98/faeg-logistica-app/commit/4feb5c8b9e90bdfe420a871424d51ea73e3884d7) |
| v1.3.4 | [`3c08a95`](https://github.com/felpontes98/faeg-logistica-app/commit/3c08a95a63dd69b71465aa358f67223122a246e5) |
| v1.3.3 | [`fd52ee1`](https://github.com/felpontes98/faeg-logistica-app/commit/fd52ee1fa09dc1675aa6eddfa6c241842e4ad7e4) |
| v1.3.2 | [`f502c4e`](https://github.com/felpontes98/faeg-logistica-app/commit/f502c4ecc82b8311208f999bb98ebf77c731f7b7) |
| v1.3.1 | [`1f4ff86`](https://github.com/felpontes98/faeg-logistica-app/commit/1f4ff86ac294763a2a8f63161755752dc17fa3d8) |
| v1.3.0 | [`c065791`](https://github.com/felpontes98/faeg-logistica-app/commit/c065791a1e43c581d80b2fb37299101273d2bf74) |

</details>

- Consultas mostra 50 fretes por página e oferece a lista inteira para ordenação. Totais e Excel incluem a seleção completa.
- Relatórios processa a aba ativa, preserva os filtros entre abas e prepara os arquivos a pedido. A base completa permanece separada na etapa 9.
- A estampa ocupa o fundo nos dois temas. A base ativa aparece abaixo do logo, antes do seletor de tema ampliado.
- A passagem da v1.3.11 para a v1.3.12 mantém o esquema V025 e o instalador Android.

## v1.3.11 — Acesso e temas

- Login e escolha de ambiente com identidade visual da FAEG. Temas claro, escuro e automático nas 11 etapas.
- A troca mostra origem e destino, pede confirmação e limpa a autorização ao fechar o diálogo.
- Ajustes de contraste, foco, alinhamento e área de toque na navegação.

## v1.3.10 — Mapa direto no roteiro e troca de ambiente legível

- Ao abrir o roteiro, exibir o mapa e as paradas da saída do frete escolhido. Um seletor compacto permite mudar de saída sem listar os endereços das demais.
- Perfil, pendências e edição ficam em Ajustar roteiro. Uma falha do mapa permite nova tentativa, mantendo disponíveis os links válidos do Google Maps.
- Botão Trocar ambiente com contraste em repouso, foco e abertura. Sem alterações no banco ou no instalador Android.
- Conferência do município de cada parada e simplificação do traçado de rotas longas.

## v1.3.9 — Roteiro do motorista e avisos internos

- Frete salvo ou ciclo por saída, Google Maps e prévia do WhatsApp com compartilhamento manual.
- Um instalador Android para os dois ambientes. Troca confirmada com limpeza da ficha e nova validação de acesso.
- V025 com cinco campos de observações opcionais e avisos ao selecionar os cadastros. O aplicativo verifica o esquema antes de operar.

## v1.3.8 — Planejamento, mapas e recuperação de gravações

- Mapa da ficha com revisão de endereços, caminhos alternativos e estimativas por trecho. O roteiro do motorista passou a reunir os fretes salvos na v1.3.9.
- Separação entre Oficial e Testes por sessão. Os dois acessos passaram a compartilhar uma implantação privada.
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
- A revisão de 31/12 desativou a pausa e a abertura automáticas antes da mudança manual de base.

## v1.3.6 — Agenda de recebimentos e relatórios

- Agenda por vencimento, com pagamentos parciais, valores sem data e parcelas a conferir.
- Períodos por operação, coleta ou entrega nas etapas 9 e 10, com datas inclusivas.
- PDF e Excel da agenda, painel com PDF e Excel filtrados e consulta com Excel da seleção. Geração da base completa em ação separada na etapa 9.
- Sem alteração no esquema de dados.

## v1.3.5 — Conferência operacional

- Revisão de vínculos, datas, parcelas previstas e pendências antes do fechamento.
- Preservação do preenchimento durante a navegação e registro de justificativas com a V022.

## v1.3.4 — Recebimentos e controles financeiros

- Proteções contra recebimentos duplicados, conferência de valores e tratamento do histórico de cancelamentos com a V020.
- A V021 permite distribuir um pagamento entre fretes do mesmo contratante e anexar um comprovante ao conjunto.

## v1.3.3 — Gravações simultâneas

- Detecção de comandos repetidos e conflitos de edição entre sessões.
- Orientação para conferir o resultado após falha de gravação antes de repetir uma ação.

## v1.3.2 — Nova verificação durante a manutenção

- A tela de manutenção passou a verificar pendências automaticamente. Esse fluxo de virada foi desativado em 31/12.

## v1.3.1 — Preparação da virada

- Programação inicial da manutenção e verificação do destino de produção. A liberação manual da v1.3.8 substituiu esse procedimento.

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

## v1.0.0 — Primeira versão independente

As alterações de 29/12 abaixo compõem a primeira versão após o encerramento do MVP.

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
