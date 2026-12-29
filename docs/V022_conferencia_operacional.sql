-- Somente após backup. Não inferir datas de operação nem reconstruir cadastros retroativamente.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
DO $alvo$
BEGIN
    IF current_schema() IS DISTINCT FROM 'public' OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns WHERE table_schema='public'
        AND table_name='recebimentos_frete' AND column_name='id_conjunto'
    ) THEN
        RAISE EXCEPTION 'V022: confira o esquema e a V021';
    END IF;
END;
$alvo$;
ALTER TABLE viagens
    ADD COLUMN IF NOT EXISTS data_operacao date,
    ADD COLUMN IF NOT EXISTS justificativa_semelhanca varchar(200),
    ADD COLUMN IF NOT EXISTS referencia_cadastral json;
ALTER TABLE viagens_despesas ADD COLUMN IF NOT EXISTS referencia_comprovante varchar(120);
ALTER TABLE ciclos_despesas ADD COLUMN IF NOT EXISTS referencia_comprovante varchar(120);
ALTER TABLE veiculos_despesas ADD COLUMN IF NOT EXISTS referencia_comprovante varchar(120);
DO $contrato$
BEGIN
    IF EXISTS (
        SELECT 1 FROM (VALUES
            ('viagens','data_operacao','date',NULL::integer),
            ('viagens','justificativa_semelhanca','character varying',200),
            ('viagens','referencia_cadastral','json',NULL),
            ('viagens_despesas','referencia_comprovante','character varying',120),
            ('ciclos_despesas','referencia_comprovante','character varying',120),
            ('veiculos_despesas','referencia_comprovante','character varying',120)
        ) AS esperado(tabela,campo,tipo,tamanho)
        LEFT JOIN information_schema.columns c
          ON c.table_schema='public' AND c.table_name=esperado.tabela AND c.column_name=esperado.campo
        WHERE c.data_type IS DISTINCT FROM esperado.tipo OR c.is_nullable IS DISTINCT FROM 'YES'
           OR c.character_maximum_length IS DISTINCT FROM esperado.tamanho OR c.column_default IS NOT NULL
    ) THEN
        RAISE EXCEPTION 'V022: estrutura incompatível';
    END IF;
END;
$contrato$;
COMMIT;
