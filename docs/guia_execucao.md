# Execução e implantação

## Requisitos

- Python 3.11 ou superior.
- PostgreSQL com conexão definida em `DATABASE_URL`.
- Dependências de [`requirements.txt`](../requirements.txt).
- [Cliente Google e lista privada de contas](acesso_google.md). Use um cliente separado para desenvolvimento e o retorno da instalação privada para Oficial e Testes.

## Execução local (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

A aplicação requer o esquema completo com 23 tabelas. Os scripts incrementais partem de uma estrutura anterior. Antes de iniciar, prepare uma cópia descartável com estrutura compatível e dados fictícios. Não execute os scripts em um banco vazio como se fossem uma instalação completa.

Em uma atualização, identifique o último nível aplicado. Após backup, restauração de ensaio e revisão das diferenças, confira em ordem as [V018 e V019](V018_plano.md), [V020](V020_controles_financeiros.sql), [V021](V021_recebimento_conjunto.sql), [V022](V022_conferencia_operacional.sql), [V023](V023_copias_preenchimento.sql), [V024](V024_registros_gravacao.sql) e [V025](V025_observacoes.sql). Aplique apenas as migrações pendentes na janela autorizada. A passagem da v1.3.11 à v1.3.12 usa o mesmo esquema.

A V024 inclui protocolos de gravação. A V025 acrescenta cinco colunas opcionais de observações de até 1.000 caracteres. Verifique leitura, inclusão e atualização pelo papel restrito de cada base. Uma reversão do código pode manter as colunas e as notas. O aplicativo verifica a compatibilidade antes de abrir as fichas.

A configuração local do banco fica no arquivo `.env`, que não integra o controle de versões. O modelo de configuração está em [`.env.example`](../.env.example).

```powershell
python -m streamlit run app.py
```

## Testes

```powershell
python -m pip install -r requirements-dev.txt
$env:DATABASE_URL = 'sqlite:///:memory:'
python -m compileall -q app.py faeg_app database views tests
python -m pytest -q tests
Remove-Item Env:DATABASE_URL
```

A suíte automatizada utiliza cenários isolados, incluindo SQLite em memória. O fluxo de integração contínua é definido em [`.github/workflows/ci.yml`](../.github/workflows/ci.yml).

## Liberação manual da FAEG

A mesma implantação privada atende Oficial e Testes. A sessão usa o destino selecionado após o login. A liberação é manual, sem horário de virada. Mantenha a seção obsoleta `virada_2027` ausente. O aplicativo recusa bancos legados e divergências de destino. Migrações, cópias e troca de conexões são externas ao aplicativo.

| Ambiente e configuração privada | Banco | Papel exclusivo |
| --- | --- | --- |
| Oficial · `DATABASE_URL` e `migracao_manual` | `faeg_oficial` | `faeg_app_oficial` |
| Testes · `ambiente_teste.url` e demais campos da seção `ambiente_teste` | `faeg_homologacao` | `faeg_app_homologacao` |

1. Para uma migração ou renovação da base, combine uma pausa no destino afetado. Concilie pendências, restaure o backup de ensaio e confira registros, vínculos, contadores e permissões. Preserve a origem e não replique lançamentos de Testes para Oficial.
2. Ensaie em ambiente isolado. Para alterar a estrutura de cada banco, use uma conexão administrativa direta no esquema `public`. Confira até a V025, com 23 tabelas, 18 sequências, os cinco campos de observações, o índice por titular e a restrição de situações de gravação. Preserve os protocolos existentes.
3. Separe a conta de migração do papel do aplicativo. Confira os acessos existentes das demais tabelas e sequências. Conceda ao aplicativo somente `SELECT`, `INSERT` e `UPDATE` na tabela nova. Verifique as funções de transação, o acesso ao esquema e a ausência de permissões para apagar protocolos, truncar a tabela ou criar objetos. O papel não deve administrar bancos ou usuários. Não reutilize o proprietário como usuário do aplicativo.
4. Na janela de implantação, mantenha o acesso privado e o login Google. Use a conexão restrita do ambiente com `sslmode=verify-full`, uma autoridade certificadora confiável e `channel_binding=require`. Na seção privada do destino indicado na tabela, informe o host exato em `servidor`, a `porta` numérica (5432 por padrão), `banco`, `usuario`, `backup_sha256` e `liberada`. A identificação do backup é a soma SHA-256 em 64 caracteres hexadecimais minúsculos do backup conferido do destino. O programa confere o formato e associa a sessão a essa referência. A restauração e a comparação do arquivo são responsabilidade do operador. Não versionar valores de Secrets.
5. Comece com `liberada = false`. Ao concluir as conferências, habilite explicitamente com o booleano `true`. A instalação precisa recarregar a configuração. Confira assinatura, identidade, 11 etapas, saldos e recuperação com o mesmo titular na web e no APK. A conferência manual da tela não grava, não muda a conexão e não executa o comando anterior. Se houver divergência, pause e reconcilie os lançamentos antes de decidir sobre reversão. Não restaure um backup sobre movimentações posteriores.

### Ensaio descartável da migração

Com os binários do PostgreSQL no PATH ou em `FAEG_PG_BIN` e OpenSSL no PATH ou em `FAEG_OPENSSL`, execute `python tests/helpers/postgres_temporario.py --migracao`. O ensaio cria um cluster temporário em loopback, certificado efêmero e usuário restrito. Usa dados fictícios, autenticação Google simulada e duas sessões PostgreSQL. Verifica a V024 em duas execuções, bloqueio e liberação da interface, cópias de trabalho, repetição de Pix e interrupção do processo antes e depois da confirmação.

## Implantação

Use um terminal separado para os testes. Na hospedagem, restrinja o acesso antes de conectar dados operacionais. Prepare uma cópia de segurança, ensaie a restauração e valide as migrações em PostgreSQL isolado. Confira a estrutura no destino antes de atualizar o código. A abertura não executa migrações. Evite rodar a sincronização legada em `database/models.py`, que pode modificar históricos.

Para identificar a compilação, compare o código exibido abaixo de Salvar Viagem com a saída de `python -c "from faeg_app.versao import identificacao; print(identificacao())"` na revisão selecionada. O identificador resume arquivos da aplicação, estilos, logo, configuração de tema e dependências diretas. Não inclui históricos, credenciais, testes, documentação nem o SHA do Git. Para atestar o SHA exato, confira também o registro do provedor.

| Ambiente | Finalidade | Dados |
| --- | --- | --- |
| Desenvolvimento | Implementação e testes | Exemplos e registros de teste |
| Testes | Homologação privada com conta autorizada | Cópia independente da operação, com registros fictícios nos ensaios |
| Operação | Uso da FAEG | Dados operacionais, com acesso restrito |

A instalação privada usa [acesso do Streamlit e login Google](acesso_google.md). A mesma URL de retorno atende os dois ambientes. O cliente de desenvolvimento usa retorno local separado. Cada banco tem conexão e permissões próprias. Consulte a [política de segurança](../SECURITY.md).

## Conferência da V024

A migração pertence ao administrador da estrutura. Use uma conta separada e restrita na aplicação. O SQL da V024 cria a tabela e o índice. O administrador deve conferir as permissões efetivas antes da liberação. O aplicativo não concede privilégios e não executa a migração.

No PostgreSQL, o papel da aplicação precisa de USAGE em public, SELECT, INSERT e UPDATE em registros_gravacao e acesso às funções de identificação e consulta da transação e à trava transacional. Não use o proprietário. CREATE no esquema, DELETE ou TRUNCATE na tabela e políticas de linha ativas para o papel impedem a abertura. O SQLite descartável só verifica a estrutura, sem simular papéis do PostgreSQL.

A aplicação verifica a chave e as colunas e consulta novamente os privilégios, o índice simples por titular e a restrição validada de situação a cada execução. Use a definição da V024. A conferência rejeita definições diferentes da forma reconhecida, mesmo quando o nome é igual. Se a abertura for bloqueada, o administrador deve confirmar o destino e o papel efetivo, revisar a migração e corrigir a causa. Selecione **Verificar novamente**. Não torne o aplicativo administrador para resolver a falha.

A conferência de catálogo não comprova capacidade de conexões. Homologue a reserva independente de protocolo com carga concorrente antes de publicar. Sem confirmação, preserve o histórico e não reenvie a gravação.

## Diagnóstico

O diagnóstico de ciclos pode ser executado em uma conexão de teste configurada na variável `DATABASE_URL`:

```powershell
python -m database.diagnostico_ciclos
```

## Recuperação

A recuperação de código utiliza uma revisão validada do repositório. A recuperação de dados e de alterações de esquema utiliza os mecanismos de backup e restauração do PostgreSQL/Neon. Os dois procedimentos são independentes.

## Atualização das despesas

A tabela `despesas_edicoes` precisa existir antes da abertura. O histórico começa com a primeira edição de uma despesa salva. As despesas já cadastradas continuam disponíveis pelos mesmos identificadores.

## Mapas opcionais

Configure `geoapify` na seção privada `[mapas]` somente no servidor. O projeto compartilha a cota do provedor. Na etapa 2, **Mapa da ficha** usa os comandos de localização e comparação. Em **Custos e prazos**, a simulação manual funciona sem a chave. Na etapa 10, abrir o roteiro ou mudar de frete ou saída solicita o mapa automaticamente quando há dados válidos. Após editar endereços, use **Ver mapa**. Se o mapa falhar, confira os links válidos das paradas e consulte a disponibilidade do provedor.
