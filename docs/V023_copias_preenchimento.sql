-- FAEG v1.3.7. Aplicação manual somente após aprovação e backup.
-- Não altera os fretes, os recebimentos ou os rascunhos manuais.
BEGIN;
CREATE TABLE IF NOT EXISTS copias_preenchimento (
    codigo varchar(32) PRIMARY KEY,
    titular varchar(64) NOT NULL,
    revisao integer NOT NULL,
    atualizado_em timestamp without time zone NOT NULL,
    conteudo text NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_copias_preenchimento_titular ON copias_preenchimento (titular);
COMMIT;
