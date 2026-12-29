-- F03 V018. Substitui a minuta da etapa 3. Execução manual, fora da aplicação.
-- Alvo esperado: a tabela public.viagens do ambiente homologado.
-- O executor deve interromper no primeiro erro. Não rodar no piloto.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

DO $alvo$
BEGIN
    IF pg_catalog.to_regclass('public.viagens') IS NULL
       OR pg_catalog.to_regclass('viagens') IS DISTINCT FROM pg_catalog.to_regclass('public.viagens')
       OR current_schema() IS DISTINCT FROM 'public' THEN
        RAISE EXCEPTION 'V018: tabela ou esquema divergente';
    END IF;
END;
$alvo$;

LOCK TABLE public.viagens IN ACCESS EXCLUSIVE MODE;
DO $estrutura$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_class
        WHERE oid = 'public.viagens'::regclass AND relkind = 'r'
    ) OR NOT EXISTS (
        SELECT 1 FROM pg_catalog.pg_attribute
        WHERE attrelid = 'public.viagens'::regclass AND attname = 'id_viagem'
          AND NOT attisdropped AND attnum > 0
    ) THEN
        RAISE EXCEPTION 'V018: a estrutura de viagens não é a esperada';
    END IF;
END;
$estrutura$;

ALTER TABLE public.viagens
    ADD COLUMN IF NOT EXISTS janela_entrega_inicio TIME WITHOUT TIME ZONE,
    ADD COLUMN IF NOT EXISTS janela_entrega_fim TIME WITHOUT TIME ZONE;

-- Verificar também colunas preexistentes antes de confirmar a transação.
DO $verificar$
BEGIN
    IF (
        SELECT count(*) FROM pg_catalog.pg_attribute
        WHERE attrelid = 'public.viagens'::regclass AND attnum > 0 AND NOT attisdropped
          AND attname IN ('janela_entrega_inicio', 'janela_entrega_fim')
          AND atttypid = 'time without time zone'::regtype AND atttypmod IN (-1, 6)
          AND NOT attnotnull AND NOT atthasdef AND attgenerated = '' AND attidentity = ''
    ) <> 2 THEN
        RAISE EXCEPTION 'V018: janela incompatível. A transação não será confirmada';
    END IF;
END;
$verificar$;
COMMIT;
