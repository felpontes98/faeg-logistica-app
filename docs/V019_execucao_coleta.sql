-- F03 V019. Migração manual após V018. Não executar no piloto.
-- A execução da coleta pertence ao frete. NULL preserva o histórico sem classificação.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

DO $alvo$
BEGIN
    IF pg_catalog.to_regclass('public.viagens') IS NULL
       OR pg_catalog.to_regclass('viagens') IS DISTINCT FROM pg_catalog.to_regclass('public.viagens')
       OR current_schema() IS DISTINCT FROM 'public' THEN
        RAISE EXCEPTION 'V019: tabela ou esquema divergente';
    END IF;
END;
$alvo$;

LOCK TABLE public.viagens IN ACCESS EXCLUSIVE MODE;
DO $estrutura$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_class
        WHERE oid = 'public.viagens'::regclass AND relkind = 'r'
    ) OR (
        SELECT count(*) FROM pg_catalog.pg_attribute
        WHERE attrelid = 'public.viagens'::regclass AND attnum > 0 AND NOT attisdropped
          AND attname IN ('id_viagem', 'id_local_coleta', 'janela_entrega_inicio', 'janela_entrega_fim')
    ) <> 4 THEN
        RAISE EXCEPTION 'V019: confira a tabela viagens e a V018';
    END IF;
END;
$estrutura$;

ALTER TABLE public.viagens
    ADD COLUMN IF NOT EXISTS execucao_coleta VARCHAR(12);

DO $verificar$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_attribute
        WHERE attrelid = 'public.viagens'::regclass AND attnum > 0 AND NOT attisdropped
          AND attname = 'execucao_coleta' AND atttypid = 'character varying'::regtype
          AND pg_catalog.format_type(atttypid, atttypmod) = 'character varying(12)'
          AND NOT attnotnull AND NOT atthasdef AND attgenerated = '' AND attidentity = ''
    ) THEN
        RAISE EXCEPTION 'V019: coluna incompatível. A transação não será confirmada';
    END IF;
END;
$verificar$;
COMMIT;
