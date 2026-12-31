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

O ambiente de validação desta revisão usou Python 3.14, PostgreSQL 18, Streamlit 1.67.0, SQLAlchemy 2.1.8 e psycopg 3.3.9. Prepare o banco de desenvolvimento com as 22 tabelas e as migrações da [V018](V018_plano.md) à [V023](V023_copias_preenchimento.sql) antes de iniciar. A abertura confere metadados. Uma base vazia precisa de estrutura prévia.

Na cópia isolada v1.3.7, use uma base descartável. Partindo da V019, confira em ordem [V020](V020_controles_financeiros.sql), [V021](V021_recebimento_conjunto.sql), [V022](V022_conferencia_operacional.sql) e [V023](V023_copias_preenchimento.sql). A V023 cria uma tabela com chave textual e um índice, sem sequência nova. A abertura do app só verifica a estrutura. Não aplicar ao ambiente oficial durante a preparação da virada. Uma implantação futura requer autorização, backup validado e revisão do inventário de tabelas.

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

## Implantação

Use um terminal separado para os testes. Na hospedagem, restrinja o acesso antes de conectar dados operacionais. Prepare uma cópia de segurança, ensaie a restauração e valide as migrações em PostgreSQL isolado. Confira a estrutura no destino antes de atualizar o código. A abertura não executa migrações. Evite rodar a sincronização legada em `database/models.py`, que pode modificar históricos.

Para identificar a compilação, compare o código exibido abaixo de Salvar Viagem com a saída de `python -c "from faeg_app.versao import identificacao; print(identificacao())"` na revisão selecionada. O identificador resume arquivos da aplicação, estilos, logo, configuração de tema e dependências diretas. Não inclui históricos, credenciais, testes, documentação nem o SHA do Git. Para atestar o SHA exato, confira também o registro do provedor.

| Ambiente | Finalidade | Dados |
| --- | --- | --- |
| Desenvolvimento | Implementação e testes | Exemplos e registros de teste |
| Demonstração | Acesso público temporário | Registros fictícios ou anonimizados em banco independente |
| Operação | Uso da FAEG | Dados operacionais, com acesso restrito |

A aplicação não implementa autenticação individual nesta versão. A segregação das bases e o acesso ao ambiente são definidos na [política de segurança](../SECURITY.md).

## Diagnóstico

O diagnóstico de ciclos pode ser executado em uma conexão de teste configurada na variável `DATABASE_URL`:

```powershell
python -m database.diagnostico_ciclos
```

## Recuperação

A recuperação de código utiliza uma revisão validada do repositório. A recuperação de dados e de alterações de esquema utiliza os mecanismos de backup e restauração do PostgreSQL/Neon. Os dois procedimentos são independentes.

## Atualização das despesas

A tabela `despesas_edicoes` precisa existir antes da abertura. O histórico começa com a primeira edição de uma despesa salva. As despesas já cadastradas continuam disponíveis pelos mesmos identificadores.
