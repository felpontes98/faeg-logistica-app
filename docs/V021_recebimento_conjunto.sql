-- Aplicação manual após V020 e conferência do destino. Não há migração na inicialização.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
DO $alvo$
BEGIN
    IF current_schema() IS DISTINCT FROM 'public' OR NOT EXISTS (
        SELECT 1 FROM information_schema.columns WHERE table_schema='public'
          AND table_name='recebimentos_frete' AND column_name='total_comprovante_pix'
    ) THEN
        RAISE EXCEPTION 'V021: confira o esquema e a V020';
    END IF;
END;
$alvo$;

CREATE TABLE IF NOT EXISTS public.recebimentos_conjuntos (
    id_conjunto serial PRIMARY KEY,
    id_cliente integer NOT NULL REFERENCES public.clientes(id_cliente),
    data_recebimento date NOT NULL,
    forma_pagamento varchar(40) NOT NULL,
    referencia varchar(120) NOT NULL,
    valor_total numeric(12,2) NOT NULL CHECK (valor_total > 0),
    tipo_arquivo varchar(24),
    resumo_arquivo varchar(64),
    arquivo bytea,
    criado_em timestamp without time zone NOT NULL,
    CHECK ((arquivo IS NULL AND tipo_arquivo IS NULL AND resumo_arquivo IS NULL)
       OR (arquivo IS NOT NULL AND tipo_arquivo IS NOT NULL AND resumo_arquivo IS NOT NULL
           AND tipo_arquivo IN ('image/jpeg','image/png','application/pdf')
           AND octet_length(arquivo) BETWEEN 1 AND 5242880))
);
ALTER TABLE public.recebimentos_frete ADD COLUMN IF NOT EXISTS id_conjunto integer
    REFERENCES public.recebimentos_conjuntos(id_conjunto);
CREATE INDEX IF NOT EXISTS ix_recebimentos_frete_id_conjunto ON public.recebimentos_frete(id_conjunto);
DO $estrutura$
BEGIN
    IF NOT EXISTS (SELECT FROM information_schema.columns WHERE table_schema='public'
       AND table_name='recebimentos_conjuntos' AND column_name='arquivo' AND data_type='bytea')
       OR NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='public.recebimentos_frete'::regclass
       AND contype='f' AND confrelid='public.recebimentos_conjuntos'::regclass
       AND conkey=ARRAY[(SELECT attnum FROM pg_attribute WHERE attrelid='public.recebimentos_frete'::regclass
       AND attname='id_conjunto')]) THEN
        RAISE EXCEPTION 'V021: estrutura incompatível';
    END IF;
END;
$estrutura$;
COMMIT;
