# Execução e implantação

## Requisitos

- Python 3.11 ou superior.
- PostgreSQL com conexão definida em `DATABASE_URL`.
- Dependências de [`requirements.txt`](../requirements.txt).
- [Cliente Google e lista privada de contas](acesso_google.md) para cada ambiente. Configure o acesso antes de enviar a revisão à implantação automática.

## Execução local (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

O ambiente de validação desta revisão usou Python 3.14, PostgreSQL 18, Streamlit 1.67.0, SQLAlchemy 2.1.8 e psycopg 3.3.9. Prepare o banco de desenvolvimento com as 23 tabelas e as migrações da [V018](V018_plano.md) à [V025](V025_observacoes.sql) antes de iniciar. A abertura confere metadados. Uma base vazia precisa de estrutura prévia.

Após a V024, aplique a [V025](V025_observacoes.sql) em cada base após restaurar e conferir o backup. Ela acrescenta cinco colunas opcionais de até 1.000 caracteres. Confira SELECT, INSERT e UPDATE para o perfil próprio de cada ambiente. Uma reversão do aplicativo pode manter as colunas e as respectivas notas.

Na cópia isolada v1.3.8, use uma base descartável. Partindo da V019, confira em ordem [V020](V020_controles_financeiros.sql), [V021](V021_recebimento_conjunto.sql), [V022](V022_conferencia_operacional.sql), [V023](V023_copias_preenchimento.sql) e [V024](V024_registros_gravacao.sql). A V024 acrescenta uma tabela com chave textual e índice por titular. O inventário esperado é de 23 tabelas e 18 sequências. Na abertura, o app confere a estrutura e, no PostgreSQL, as permissões efetivas para os protocolos. Não aplicar ao ambiente oficial durante a preparação da virada. Uma implantação futura requer autorização, backup validado e revisão do inventário de tabelas.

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

A v1.3.8 não programa uma data de fechamento ou abertura. A versão em desenvolvimento deve continuar separada da instalação publicada até a aprovação da troca. **Não publique esta candidata apontando para o banco antigo.** A instalação oficial bloqueia a origem, o destino de 2027 anterior, a homologação e a presença da seção antiga `virada_2027`. A troca da conexão e a execução da V024 são ações externas ao aplicativo.

| Instalação | Banco | Papel exclusivo |
| --- | --- | --- |
| Oficial com retorno Google da FAEG | `faeg_oficial` | `faeg_app_oficial` |
| Homologação com retorno Google separado | `faeg_homologacao` | `faeg_app_homologacao` |

1. Combine uma pausa dos lançamentos antes da mudança. Confira as alterações desde a carga e concilie as pendências de cada conta na base de origem. Faça e restaure backups recentes. Confira dados, vínculos, contadores e permissões. Preserve a origem. A carga inicial prevista tem 1 motorista, 1 veículo e 6 clientes. Os locais de coleta e entrega precisarão de cadastro próprio. Esses números servem para a primeira conferência e não limitam o uso posterior.
2. Em janela autorizada, ensaie primeiro em homologação. Para cada banco, use uma conexão administrativa **direta** no esquema `public`. Aplique a [V024](V024_registros_gravacao.sql) após a V023 e confira 23 tabelas, 18 sequências e a preservação dos registros. Em base nova, confira que `registros_gravacao` começa vazia. Não esvazie uma tabela usada. Confira o índice por titular e a restrição das três situações.
3. Separe a conta de migração do papel do aplicativo. Confira os acessos existentes das demais tabelas e sequências. Conceda ao aplicativo somente `SELECT`, `INSERT` e `UPDATE` na tabela nova. Verifique as funções de transação, o acesso ao esquema e a ausência de permissões para apagar protocolos, truncar a tabela ou criar objetos. O papel não deve administrar bancos ou usuários. Não reutilize o proprietário como usuário do aplicativo.
4. Na futura janela de implantação, mantenha o acesso privado e o login Google. Use a conexão restrita do ambiente com `sslmode=verify-full`, uma autoridade certificadora confiável e `channel_binding=require`. Na seção privada `migracao_manual`, informe o host exato em `servidor`, a `porta` numérica (5432 por padrão), `banco`, `usuario`, `backup_sha256` e `liberada`. A identificação do backup é a soma SHA-256 em 64 caracteres hexadecimais minúsculos do backup conferido do destino. O programa confere o formato e associa a sessão a essa referência. A restauração e a comparação do arquivo são responsabilidade do operador. Não versionar valores de Secrets.
5. Comece com `liberada = false`. Ao concluir as conferências, habilite explicitamente com o booleano `true`. A instalação precisa recarregar a configuração. Confira assinatura, identidade, 11 etapas, saldos e recuperação com o mesmo titular na web e no APK. A conferência manual da tela não grava, não muda a conexão e não executa o comando anterior. Se houver divergência, pause e reconcilie os lançamentos antes de decidir sobre reversão. Não restaure um backup sobre movimentações posteriores.

### Ensaio descartável da migração

Com os binários do PostgreSQL no PATH ou em `FAEG_PG_BIN` e OpenSSL no PATH ou em `FAEG_OPENSSL`, execute `python tests/helpers/postgres_temporario.py --migracao`. O ensaio cria um cluster temporário em loopback, certificado efêmero e usuário restrito. Usa dados fictícios, autenticação Google simulada e duas sessões PostgreSQL. Verifica a V024 em duas execuções, bloqueio e liberação da interface, cópias de trabalho, repetição de Pix e interrupção do processo antes e depois da confirmação.

## Implantação

Use um terminal separado para os testes. Na hospedagem, restrinja o acesso antes de conectar dados operacionais. Prepare uma cópia de segurança, ensaie a restauração e valide as migrações em PostgreSQL isolado. Confira a estrutura no destino antes de atualizar o código. A abertura não executa migrações. Evite rodar a sincronização legada em `database/models.py`, que pode modificar históricos.

Para identificar a compilação, compare o código exibido abaixo de Salvar Viagem com a saída de `python -c "from faeg_app.versao import identificacao; print(identificacao())"` na revisão selecionada. O identificador resume arquivos da aplicação, estilos, logo, configuração de tema e dependências diretas. Não inclui históricos, credenciais, testes, documentação nem o SHA do Git. Para atestar o SHA exato, confira também o registro do provedor.

| Ambiente | Finalidade | Dados |
| --- | --- | --- |
| Desenvolvimento | Implementação e testes | Exemplos e registros de teste |
| Demonstração | Acesso público temporário | Registros fictícios ou anonimizados em banco independente |
| Operação | Uso da FAEG | Dados operacionais, com acesso restrito |

Na instalação da FAEG, mantenha o Streamlit privado e exija também o [login Google individual autorizado](acesso_google.md). Cada ambiente usa seu próprio retorno do Google, configuração e acesso ao banco. Uma sessão existente pode dispensar uma das telas. A autorização continua obrigatória nas duas camadas. Consulte a [política de segurança](../SECURITY.md).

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

Configure a chave Geoapify somente no servidor, no campo `geoapify` da seção privada `[mapas]`. Não a envie ao navegador, aos relatórios ou ao repositório. Sem a chave, a simulação manual continua disponível. A busca de endereços brasileiros e a consulta dos trajetos e imagens são ações explícitas do operador. O limite da interface é de 16 pontos por consulta. A cota é compartilhada pelo projeto. Verifique o consumo no painel do provedor.
