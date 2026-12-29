-- Conferência manual antes e depois de V018. Somente metadados.
BEGIN READ ONLY;
SET LOCAL statement_timeout = '15s';
WITH esperadas(nome) AS (
    VALUES ('janela_entrega_inicio'), ('janela_entrega_fim')
)
SELECT current_database() AS banco, current_schema() AS esquema,
       e.nome AS coluna,
       pg_catalog.format_type(a.atttypid, a.atttypmod) AS tipo,
       CASE
           WHEN c.oid IS NULL OR c.relkind <> 'r' OR current_schema() IS DISTINCT FROM 'public'
                OR pg_catalog.to_regclass('viagens') IS DISTINCT FROM c.oid
                OR NOT EXISTS (SELECT 1 FROM pg_catalog.pg_attribute i
                               WHERE i.attrelid = c.oid AND i.attname = 'id_viagem'
                                 AND i.attnum > 0 AND NOT i.attisdropped)
               THEN 'BLOQUEAR_ALVO'
           WHEN a.attname IS NULL THEN 'PENDENTE'
           WHEN a.atttypid = 'time without time zone'::regtype AND a.atttypmod IN (-1, 6)
                AND NOT a.attnotnull AND NOT a.atthasdef AND a.attgenerated = '' AND a.attidentity = ''
               THEN 'COMPATIVEL'
           ELSE 'BLOQUEAR_TIPO'
       END AS situacao
FROM esperadas e
LEFT JOIN pg_catalog.pg_class c ON c.oid = pg_catalog.to_regclass('public.viagens')
LEFT JOIN pg_catalog.pg_attribute a
       ON a.attrelid = c.oid AND a.attname = e.nome AND a.attnum > 0 AND NOT a.attisdropped
ORDER BY e.nome;
COMMIT;
