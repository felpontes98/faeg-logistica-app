# Diretrizes de desenvolvimento

O desenvolvimento utiliza Git para versionamento, issues para registro de demandas e testes automatizados para apoiar a manutenção das funcionalidades.

## Processo de alteração

1. Registrar a demanda e os critérios de aceite.
2. Criar uma branch com o escopo da alteração (`feature/`, `fix/` ou `docs/`).
3. Desenvolver a mudança com testes adequados aos componentes afetados.
4. Executar os testes e conferir o diff antes da integração.
5. Integrar as alterações à branch principal após revisão.

```powershell
python -m compileall -q app.py faeg_app database views tests
python -m pytest -q tests
git diff --check
```

## Convenções

- Arquivos de texto usam UTF-8 e finais de linha LF. O EditorConfig e o Git aplicam a mesma convenção no Windows, Linux e macOS.
- Código Python com funções e módulos organizados por responsabilidade.
- Nomes expressivos e comentários reservados para regras de negócio, decisões técnicas e condições não evidentes.
- Documentação em português, com termos padronizados pelo [glossário](docs/glossario.md).
- Requisitos identificados por `RF-XX`, regras de domínio centralizadas em [regras de negócio](docs/regras_negocio.md) e arquitetura descrita na [documentação técnica](docs/arquitetura_aplicacao.md).
- Mudanças no banco acompanhadas de avaliação de compatibilidade, ensaio em PostgreSQL isolado e plano de recuperação.
- Credenciais e dados pessoais ou financeiros reais fora do repositório, dos testes e das evidências públicas.

## Revisão

A descrição da alteração registra seu objetivo, os módulos afetados, os testes executados e eventuais impactos em persistência ou relatórios.

## Versões e releases

- Registre cada versão funcional no [histórico](CHANGELOG.md) em ordem decrescente. Identifique mudanças no banco, no acesso e no Android. Preserve marcos antigos e indique regras substituídas.
- Para uma entrega estável, confira a revisão da `main`, a integração contínua e a identificação exibida pelo sistema. Uma release pode reunir várias correções da mesma série. Registre a faixa coberta e compare com a última tag publicada.
- Use uma tag anotada `vMAIOR.MENOR.CORREÇÃO` na revisão aprovada, sem mover tags existentes. Na release, descreva mudanças, Android, migrações, validação e pendências. Distribua o APK internamente.
- Revise o README, o guia operacional, os requisitos, as regras, os diagramas e os testes afetados. A versão do instalador só muda quando o pacote Android muda.
