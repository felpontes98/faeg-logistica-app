-- Ensaio da v1.3.8. Aplicação manual em base descartável.
-- A aplicação precisa de SELECT, INSERT e UPDATE nesta tabela.
BEGIN;
CREATE TABLE IF NOT EXISTS registros_gravacao (
    codigo varchar(32) PRIMARY KEY,
    titular varchar(64) NOT NULL,
    destino varchar(64) NOT NULL,
    operacao varchar(32) NOT NULL,
    referencia integer,
    instante timestamp without time zone NOT NULL,
    xid varchar(20),
    situacao varchar(10) NOT NULL,
    CONSTRAINT ck_gravacao_situacao CHECK (situacao IN ('pendente','confirmada','desfeita'))
);
CREATE INDEX IF NOT EXISTS ix_registros_gravacao_titular ON registros_gravacao (titular);
COMMIT;
