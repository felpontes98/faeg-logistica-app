"""Somente no cluster temporário criado e conferido por postgres_temporario."""
from pathlib import Path

import pytest
from sqlalchemy import inspect

from database.models import Base
from faeg_app.bootstrap import conferir_estrutura
from faeg_app.contrato_gravacoes import problema_v024


@pytest.fixture
def banco(request):
    motor = request.config.faeg_teste_pg
    assert motor.url.host == "127.0.0.1" and motor.url.username == "ensaio"
    assert motor.url.database == "postgres"
    with motor.connect() as c:
        pasta = Path(c.exec_driver_sql("SHOW data_directory").scalar_one())
        assert pasta.name == "dados" and pasta.parent.name.startswith("faeg-teste-pg-")
        # Só para o ensaio. Tudo, inclusive o papel, é revertido ao fechar a conexão.
        Base.metadata.create_all(c)
        c.exec_driver_sql("CREATE ROLE operador_ficticio NOLOGIN")
        c.exec_driver_sql("GRANT USAGE ON SCHEMA public TO operador_ficticio")
        c.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON public.registros_gravacao TO operador_ficticio")
        yield c


def verificar(c):
    c.exec_driver_sql("SET LOCAL ROLE operador_ficticio")
    try:
        return problema_v024(inspect(c))
    finally:
        c.exec_driver_sql("RESET ROLE")


@pytest.mark.parametrize("mudanca", [
    "REVOKE SELECT ON registros_gravacao FROM operador_ficticio",
    "REVOKE UPDATE ON registros_gravacao FROM operador_ficticio",
    "REVOKE INSERT ON registros_gravacao FROM operador_ficticio",
    "GRANT DELETE ON registros_gravacao TO operador_ficticio",
    "GRANT TRUNCATE ON registros_gravacao TO operador_ficticio",
    "GRANT CREATE ON SCHEMA public TO operador_ficticio",
    "REVOKE EXECUTE ON FUNCTION pg_catalog.pg_xact_status(xid8) FROM PUBLIC",
    "ALTER TABLE registros_gravacao ENABLE ROW LEVEL SECURITY",
    "DROP INDEX ix_registros_gravacao_titular",
    "ALTER TABLE registros_gravacao DROP CONSTRAINT ck_gravacao_situacao",
    "CREATE TEMP TABLE registros_gravacao (codigo text)",
])
def test_detecta_alteracao_e_recupera(banco, mudanca):
    assert verificar(banco) is None
    ponto = banco.begin_nested()
    banco.exec_driver_sql(mudanca)
    assert verificar(banco)
    ponto.rollback()
    assert verificar(banco) is None


@pytest.mark.parametrize("definicao", [
    "ON registros_gravacao (destino)",
    "ON registros_gravacao (titular) WHERE situacao='pendente'",
    "ON registros_gravacao (titular, codigo)",
])
def test_nome_correto_nao_garante_indice(banco, definicao):
    banco.exec_driver_sql("DROP INDEX ix_registros_gravacao_titular")
    banco.exec_driver_sql("CREATE INDEX ix_registros_gravacao_titular " + definicao)
    assert "índice" in verificar(banco)


@pytest.mark.parametrize("regra", [
    "CHECK (situacao IN ('desfeita', 'pendente', 'confirmada')) NOT VALID",
    "CHECK (situacao IN ('pendente', 'confirmada', 'desfeita', 'outra'))",
    "CHECK (situacao IN ('pendente', 'confirmada', 'desfeita') OR referencia IS NULL)",
    "CHECK (situacao IN ('pendente', 'confirmada'))",
])
def test_nao_aceita_regra_parcial(banco, regra):
    banco.exec_driver_sql("ALTER TABLE registros_gravacao DROP CONSTRAINT ck_gravacao_situacao")
    banco.exec_driver_sql("ALTER TABLE registros_gravacao ADD CONSTRAINT ck_gravacao_situacao " + regra)
    assert "regra" in verificar(banco)


def test_contrato_usa_papel_efetivo_e_nao_grava(banco):
    assert not conferir_estrutura(inspect(banco), Base.metadata.tables)
    banco.exec_driver_sql("SET LOCAL ROLE operador_ficticio")
    assert conferir_estrutura(inspect(banco), Base.metadata.tables)
    assert banco.exec_driver_sql("SELECT count(*) FROM registros_gravacao").scalar_one() == 0
