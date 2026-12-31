"""Relógio controlado, endereço reservado e conexões fictícias. Sem acesso ao Neon."""
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from faeg_app import virada as v


URL = make_url("postgresql+psycopg://teste_app_producao_2027@db.example.invalid/teste_producao_2027")
PREPARO = dict(servidor=URL.host, banco=URL.database, usuario=URL.username, backup_sha256="a" * 64)


@pytest.fixture(autouse=True)
def simular_calendario_anterior(monkeypatch):
    """Preserva a cobertura do fluxo antigo. O modo padrão é testado em test_origem_manual."""
    monkeypatch.setattr(v, "VIRADA_AUTOMATICA", True)


def conexao(hora):
    con = MagicMock()
    con.engine.url = URL
    con.connection.driver_connection.pgconn.ssl_in_use = True
    con.exec_driver_sql.return_value.one.return_value = (URL.database, URL.username, hora, "public")
    return con


@pytest.mark.parametrize("instante,estado", [
    ("2026-12-31T20:59:59.999999", "origem"),
    ("2026-12-31T21:00:00", "manutencao"),
    ("2027-01-01T03:04:59.999999", "manutencao"),
    ("2027-01-01T03:05:00", "producao"),
    ("2028-01-01T00:00:00", "producao"),
])
def test_limites_utc(instante, estado):
    assert v.fase(datetime.fromisoformat(instante).replace(tzinfo=timezone.utc)) == estado


@pytest.mark.parametrize("mudanca", [
    {"backup_sha256": ""}, {"backup_sha256": "a"*63}, {"banco": "origem"},
    {"usuario": "admin"}, {"servidor": "outro.example.invalid"},
])
def test_atestado_incompleto_ou_incorreto(monkeypatch, mudanca):
    monkeypatch.setattr(v, "agora", lambda: v.ABERTURA)
    con = conexao(v.ABERTURA)
    assert not v.conferir_destino(con, dict(PREPARO, **mudanca))
    con.exec_driver_sql.assert_not_called()


@pytest.mark.parametrize("indice,valor", [
    (0, "homologacao"), (1, "admin"), (2, v.PAUSA), (3, "outro"),
])
def test_identidade_efetiva(monkeypatch, indice, valor):
    monkeypatch.setattr(v, "agora", lambda: v.ABERTURA)
    con = conexao(v.ABERTURA)
    row = list(con.exec_driver_sql.return_value.one.return_value)
    row[indice] = valor
    con.exec_driver_sql.return_value.one.return_value = row
    assert not v.conferir_destino(con, PREPARO)


def test_sem_tls_e_destino_errado_mesmo_se_declarado(monkeypatch):
    monkeypatch.setattr(v, "agora", lambda: v.ABERTURA)
    con = conexao(v.ABERTURA)
    con.connection.driver_connection.pgconn.ssl_in_use = False
    assert not v.conferir_destino(con, PREPARO)
    con.connection.driver_connection.pgconn.ssl_in_use = True
    con.engine.url = URL.set(database="origem")
    assert not v.conferir_destino(con, dict(PREPARO, banco="origem"))


def test_transacao_anterior_bloqueada_na_pausa(monkeypatch):
    from sqlalchemy import text
    engine = create_engine("sqlite:///:memory:")
    fabrica = sessionmaker(bind=engine)
    v._instalar_protecao(fabrica)
    v._instalar_protecao(fabrica)
    monkeypatch.setattr(v.st, "secrets", {})
    monkeypatch.setattr(v, "agora", lambda: v.PAUSA - v.timedelta(seconds=1))
    with fabrica() as sessao:
        sessao.execute(text("create table exemplo (id integer)"))
        sessao.execute(text("insert into exemplo values (1)"))
        sessao.commit()
        sessao.execute(text("insert into exemplo values (2)"))
        monkeypatch.setattr(v, "agora", lambda: v.PAUSA)
        with pytest.raises(RuntimeError, match="bloqueada"):
            sessao.commit()
        sessao.rollback()
        assert sessao.scalar(text("select count(*) from exemplo")) == 1


def test_gravacao_apenas_em_producao_conferida(monkeypatch):
    sessao = MagicMock()
    sessao.connection.return_value = conexao(v.ABERTURA)
    monkeypatch.setattr(v, "agora", lambda: v.ABERTURA)
    monkeypatch.setattr(v.st, "secrets", {})
    with pytest.raises(RuntimeError):
        v._proteger_gravacao(sessao)
    monkeypatch.setattr(v.st, "secrets", {"virada_2027": PREPARO})
    v._proteger_gravacao(sessao)


@pytest.mark.parametrize("hora,pronta,esperado", [
    (v.PAUSA-v.timedelta(seconds=1), False, "origem"),
    (v.PAUSA, False, "bloqueada"), (v.PAUSA, True, "bloqueada"),
    (v.ABERTURA-v.timedelta(seconds=1), True, "bloqueada"),
    (v.ABERTURA, False, "bloqueada"), (v.ABERTURA, True, "producao"),
    (v.ABERTURA+v.timedelta(days=15), True, "producao"),
])
def test_interface_e_sessao_antiga(monkeypatch, hora, pronta, esperado):
    import database.connection as db
    estado = {"_conta_faeg": "ficticia", "viagem_ativa_id": 50, "_periodo_faeg": "origem"}
    monkeypatch.setattr(v.st, "session_state", estado)
    monkeypatch.setattr(v.st, "secrets", {"virada_2027": PREPARO} if pronta else {})
    monkeypatch.setattr(v, "agora", lambda: hora)
    banco = MagicMock()
    banco.url = URL if pronta else URL.set(database="origem")
    banco.connect.return_value.__enter__.return_value = conexao(hora)
    monkeypatch.setattr(db, "engine", banco)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker())
    tela = MagicMock()
    monkeypatch.setattr(v, "_manutencao", tela)
    v.exigir_liberacao(None)
    assert tela.called == (esperado == "bloqueada")
    assert ("viagem_ativa_id" in estado) == (esperado == "origem")
    assert estado["_conta_faeg"] == "ficticia"
    if not pronta:
        banco.connect.assert_not_called()


def test_ordem_do_bloqueio():
    codigo = (Path(__file__).parents[1] / "app.py").read_text(encoding="utf8")
    assert codigo.index("exigir_acesso(provedor)") < codigo.index("exigir_liberacao(provedor)") < codigo.index("from faeg_app.bootstrap")


def test_relogio_da_manutencao_sem_recarga_imediata(monkeypatch):
    # Simula a montagem síncrona do fragmento e os ciclos disparados pelo navegador.
    ciclos = []

    def agendar(*, run_every):
        assert run_every == 15

        def registrar(funcao):
            ciclos.append(funcao)
            return funcao

        return registrar

    instante = [v.ABERTURA - v.timedelta(seconds=16)]
    monkeypatch.setattr(v, "agora", lambda: instante[0])
    monkeypatch.setattr(v.st, "fragment", agendar)
    monkeypatch.setattr(v.st, "caption", MagicMock())
    recarregar = MagicMock()
    monkeypatch.setattr(v.st, "rerun", recarregar)
    v._aguardar()
    instante[0] += v.timedelta(seconds=15)
    ciclos[-1]()
    recarregar.assert_not_called()

    instante[0] = v.ABERTURA
    ciclos[-1]()
    recarregar.assert_called_once_with()
    for numero in range(1, 4):
        v._aguardar()  # nova página com aviso amarelo
        assert recarregar.call_count == numero
        instante[0] += v.timedelta(seconds=15)
        ciclos[-1]()
        assert recarregar.call_count == numero + 1


def test_manutencao_e_abertura_no_streamlit(monkeypatch):
    from streamlit.testing.v1 import AppTest
    import database.connection as db
    instante = [v.PAUSA]
    monkeypatch.setattr(v, "agora", lambda: instante[0])
    banco = MagicMock()
    banco.url = URL
    monkeypatch.setattr(db, "engine", banco)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker())
    app = AppTest.from_string(
        "import streamlit as st\nfrom faeg_app.virada import exigir_liberacao\n"
        "st.session_state['_conta_faeg']='exemplo'\n"
        "exigir_liberacao(None)\nst.success('Acesso à operação')"
    )
    app.secrets["virada_2027"] = PREPARO
    banco.connect.return_value.__enter__.return_value = conexao(v.PAUSA)
    app.run(timeout=8)
    assert not app.exception and "Conexão de produção conferida" in app.success[0].value
    assert not any("Acesso à operação" in msg.value for msg in app.success)
    assert any("a cada 15 segundos" in c.value for c in app.caption)
    instante[0] = v.ABERTURA
    app.run()
    assert not app.exception and not app.success and app.warning
    assert any("a cada 15 segundos" in c.value for c in app.caption)
    assert banco.connect.call_count == 2
    banco.connect.side_effect = OSError("detalhe privado da conexão fictícia")
    app.run()
    assert not app.exception and not app.success and app.warning
    assert "detalhe privado" not in app.warning[0].value
    assert any("a cada 15 segundos" in c.value for c in app.caption)
    assert banco.connect.call_count == 3
    banco.connect.side_effect = None
    banco.connect.return_value.__enter__.return_value = conexao(v.ABERTURA)
    app.run()
    assert not app.exception and app.success[0].value == "Acesso à operação"
    assert not app.warning and not app.caption and not app.button
    assert banco.connect.call_count == 4
