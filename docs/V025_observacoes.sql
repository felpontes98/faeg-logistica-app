-- V025. Somente dados internos opcionais, sem preencher registros anteriores.
BEGIN;
SET LOCAL lock_timeout = '4s';
ALTER TABLE public.motoristas ADD COLUMN IF NOT EXISTS observacao_interna varchar(1000);
ALTER TABLE public.veiculos ADD COLUMN IF NOT EXISTS observacao_interna varchar(1000);
ALTER TABLE public.clientes ADD COLUMN IF NOT EXISTS observacao_interna varchar(1000);
ALTER TABLE public.locais ADD COLUMN IF NOT EXISTS observacao_interna varchar(1000);
ALTER TABLE public.fornecedores ADD COLUMN IF NOT EXISTS observacao_interna varchar(1000);
COMMIT;
