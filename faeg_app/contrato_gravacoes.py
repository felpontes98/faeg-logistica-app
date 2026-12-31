"""Pré-requisitos da V024. Consulta somente o catálogo, sem simular uma gravação."""
from contextlib import nullcontext
from itertools import permutations
from re import fullmatch

from sqlalchemy import text
from sqlalchemy.engine import Connection

from faeg_app.registros import SITUACOES


# Uma consulta por abertura/atualização, na identidade efetiva da conexão do app.
# Uma política de linhas ativa ou uma tabela temporária homônima pode esconder
# uma confirmação. Tratar esses destinos como incompatíveis com o desenho da V024.
_CONTRATO = text("""
SELECT
  current_schema() = 'public'
  AND to_regclass('registros_gravacao') = t.oid
  AND t.relkind = 'r' AND t.relpersistence = 'p'
  AND NOT row_security_active(t.oid)
  AND has_schema_privilege(n.oid, 'USAGE')
  AND has_table_privilege(t.oid, 'SELECT')
  AND has_table_privilege(t.oid, 'INSERT')
  AND has_table_privilege(t.oid, 'UPDATE')
  AND has_function_privilege('pg_catalog.pg_current_xact_id()', 'EXECUTE')
  AND has_function_privilege('pg_catalog.pg_xact_status(xid8)', 'EXECUTE')
  AND has_function_privilege('pg_catalog.pg_advisory_xact_lock(bigint)', 'EXECUTE')
  AS acesso,
  NOT has_table_privilege(t.oid, 'DELETE')
  AND NOT has_table_privilege(t.oid, 'TRUNCATE')
  AND NOT has_schema_privilege(n.oid, 'CREATE') AS restrito,
  EXISTS (
    SELECT 1
    FROM pg_catalog.pg_index i
    JOIN pg_catalog.pg_class ix ON ix.oid = i.indexrelid
    JOIN pg_catalog.pg_am am ON am.oid = ix.relam
    JOIN pg_catalog.pg_attribute a ON a.attrelid = t.oid AND a.attnum = i.indkey[0]
    WHERE i.indrelid = t.oid AND i.indisvalid AND i.indisready AND i.indislive
      AND NOT i.indisunique AND i.indpred IS NULL AND i.indexprs IS NULL
      AND i.indnatts = 1 AND a.attname = 'titular' AND am.amname = 'btree'
      AND ix.relname = 'ix_registros_gravacao_titular'
  ) AS indice,
  (SELECT pg_catalog.pg_get_constraintdef(c.oid)
   FROM pg_catalog.pg_constraint c
   WHERE c.conrelid = t.oid AND c.contype = 'c' AND c.convalidated
     AND c.conname = 'ck_gravacao_situacao') AS regra
FROM pg_catalog.pg_class t
JOIN pg_catalog.pg_namespace n ON n.oid = t.relnamespace
WHERE n.nspname = 'public' AND t.relname = 'registros_gravacao'
""")


def _regras_aceitas():
    # O catálogo do PostgreSQL expande o IN em ANY. Comparar toda a expressão
    # canônica da V024, sem executar a definição e sem aceitar cláusulas extras.
    for ordem in permutations(SITUACOES):
        valores = ", ".join(f"'{s}'::character varying" for s in ordem)
        yield f"CHECK (((situacao)::text = ANY ((ARRAY[{valores}])::text[])))"


_REGRAS_POSTGRES = frozenset(_regras_aceitas())
_REGRAS_SQLITE = tuple(
    r"situacao\s+IN\s*\(\s*" + r"\s*,\s*".join(f"'{s}'" for s in ordem) + r"\s*\)"
    for ordem in permutations(SITUACOES)
)


def _sqlite(inspetor):
    tabela = "registros_gravacao"
    indices = inspetor.get_indexes(tabela)
    regras = inspetor.get_check_constraints(tabela)
    indice = any(i["name"] == "ix_registros_gravacao_titular"
                 and i["column_names"] == ["titular"] and not i["unique"]
                 and i.get("dialect_options", {}).get("sqlite_where") is None for i in indices)
    regra = any(c["name"] == "ck_gravacao_situacao"
                and any(fullmatch(expr, c["sqltext"].strip()) for expr in _REGRAS_SQLITE)
                for c in regras)
    return indice and regra


def problema_v024(inspetor):
    """Devolver só orientações fixas. SQLite local não possui papéis PostgreSQL."""
    if inspetor.dialect.name == "sqlite":
        if _sqlite(inspetor):
            return None
    elif inspetor.dialect.name == "postgresql":
        motor = inspetor.bind
        with (nullcontext(motor) if isinstance(motor, Connection) else motor.connect()) as conn:
            dados = conn.execute(_CONTRATO).mappings().one_or_none()
        if dados:
            if not dados["acesso"]:
                return "Peça ao administrador para conferir as permissões de leitura, gravação e consulta de transações."
            if not dados["restrito"]:
                return "Peça ao administrador para restringir as permissões de exclusão e criação do usuário da aplicação."
            if dados["indice"] and dados["regra"] in _REGRAS_POSTGRES:
                return None
    return "Peça ao administrador para conferir a tabela de protocolos, o índice por titular e a regra de situação."
