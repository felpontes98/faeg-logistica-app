-- F03 v1.3.4. Preparação manual e aditiva. Nunca executada na abertura do app.
-- Somente após conferência de destino, backup e autorização de migração.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
DO $alvo$
BEGIN
    IF current_schema() IS DISTINCT FROM 'public'
       OR to_regclass('viagens') IS DISTINCT FROM to_regclass('public.viagens')
       OR to_regclass('recebimentos_frete') IS DISTINCT FROM to_regclass('public.recebimentos_frete') THEN
        RAISE EXCEPTION 'V020: confira o esquema de destino';
    END IF;
END;
$alvo$;

ALTER TABLE public.viagens ADD COLUMN IF NOT EXISTS motivo_cancelamento varchar(200);
ALTER TABLE public.recebimentos_frete ADD COLUMN IF NOT EXISTS total_comprovante_pix numeric(12,2);

DO $estrutura$
BEGIN
    IF (SELECT count(*) FROM information_schema.columns
        WHERE table_schema='public' AND is_nullable='YES' AND column_default IS NULL
          AND is_generated='NEVER'
          AND ((table_name='viagens' AND column_name='motivo_cancelamento'
                AND data_type='character varying' AND character_maximum_length=200)
            OR (table_name='recebimentos_frete' AND column_name='total_comprovante_pix'
                AND data_type='numeric' AND numeric_precision=12 AND numeric_scale=2))) <> 2 THEN
        RAISE EXCEPTION 'V020: colunas incompatíveis, transação cancelada';
    END IF;
END;
$estrutura$;
COMMIT;
