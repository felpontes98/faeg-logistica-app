"""Liberação manual. O endereço e a identidade usados neste arquivo são fictícios."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

from faeg_app import virada as v

URL = make_url("postgresql+psycopg://faeg_app_oficial@db.example.invalid/faeg_oficial"
               "?sslmode=verify-full&channel_binding=require")
PREPARO = dict(servidor=URL.host, banco=URL.database, usuario=URL.username,
               backup_sha256="a" * 64, liberada=True)


def conexao(url=URL):
    con = MagicMock()
    con.engine.url = url
    con.connection.driver_connection.pgconn.ssl_in_use = True
    con.exec_driver_sql.return_value.one.return_value = (
        url.database, url.username, url.username, "public", True, True)
    return con


def instalar(monkeypatch, con, estado, config):
    import database.connection as db
    monkeypatch.setattr(v.st, "session_state", estado)
    monkeypatch.setattr(v.st, "secrets", config)
    monkeypatch.setattr(db, "engine", con.engine)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker())
    con.engine.connect.return_value.__enter__.return_value = con
    monkeypatch.setattr(v, "_bloquear", MagicMock(side_effect=RuntimeError("bloqueio")))
    return SimpleNamespace(virada_faeg=True)


@pytest.mark.parametrize("mudanca", [
    {"liberada": False}, {"liberada": "true"}, {"liberada": 1}, {"servidor": "outro.invalid"},
    {"backup_sha256": ""}, {"backup_sha256": "x"*64}, {"backup_sha256": "0"*63},
    {"backup_sha256": None}, {"porta": 6432}, {"banco": "neondb"}, {"usuario": "dono"},
])
def test_preparo_invalido_nao_abre_conexao(monkeypatch, mudanca):
    con = conexao()
    prov = instalar(monkeypatch, con, {"_conta_faeg": "alfa"},
                    {"migracao_manual": dict(PREPARO, **mudanca)})
    with pytest.raises(RuntimeError, match="bloqueio"):
        v.exigir_liberacao(prov)
    con.engine.connect.assert_not_called()


@pytest.mark.parametrize("indice,valor", [
    (0, "neondb"), (1, "outra"), (2, "proprietario"), (3, "outro"), (4, False), (5, False)
])
def test_identidade_efetiva_e_restricoes(indice, valor):
    con = conexao()
    linha = list(con.exec_driver_sql.return_value.one.return_value)
    linha[indice] = valor
    con.exec_driver_sql.return_value.one.return_value = linha
    assert not v._identidade(con)


def test_sem_tls():
    con = conexao()
    con.connection.driver_connection.pgconn.ssl_in_use = False
    assert not v._identidade(con)
    con.exec_driver_sql.assert_not_called()


@pytest.mark.parametrize("url", [
    URL.set(database="neondb"), URL.set(database="faeg_producao_2027"),
    URL.set(database="outro"), URL.set(username="outro"), URL.set(host="outra.invalid"),
    URL.update_query_dict({"host": "outra.invalid"}), URL.update_query_dict({"sslmode": "prefer"}),
    URL.update_query_dict({"channel_binding": "disable"}), URL.set(port=6543),
])
def test_destino_inesperado_recusado(monkeypatch, url):
    monkeypatch.setattr(v.st, "secrets", {"migracao_manual": PREPARO})
    assert not v._autorizacao(url, True)


def test_homologacao_separada(monkeypatch):
    url = URL.set(database=v.HOMOLOGACAO[0], username=v.HOMOLOGACAO[1])
    con = conexao(url)
    cfg = dict(PREPARO, banco=url.database, usuario=url.username)
    estado = {"_conta_faeg": "alfa"}
    prov = instalar(monkeypatch, con, estado, {"migracao_manual": cfg})
    with pytest.raises(RuntimeError, match="bloqueio"):
        v.exigir_liberacao(prov)
    prov.virada_faeg = False
    v.exigir_liberacao(prov)
    assert estado["_periodo_faeg"] == "homologacao"
    assert not v._autorizacao(URL, False)


@pytest.mark.parametrize("cfg", [{}, {"virada_2027": PREPARO},
                                 {"virada_2027": {}, "migracao_manual": PREPARO}])
def test_ausencia_ou_sobra_de_preparo_bloqueia(monkeypatch, cfg):
    con = conexao()
    prov = instalar(monkeypatch, con, {"_conta_faeg": "alfa"}, cfg)
    with pytest.raises(RuntimeError, match="bloqueio"):
        v.exigir_liberacao(prov)
    con.engine.connect.assert_not_called()


def test_ordem_da_liberacao():
    codigo = (Path(__file__).parents[1] / "app.py").read_text(encoding="utf8")
    posicoes = [codigo.index(s) for s in ("exigir_acesso(provedor)", "exigir_liberacao(provedor)",
                                        "exigir_esquema_compativel()", "verificar_pendencia(st, engine)",
                                        "carregar_listas_base()")]
    assert posicoes == sorted(posicoes)


def test_erro_de_conexao_nao_revela_dados_e_permite_rever(monkeypatch):
    import database.connection as db
    con = conexao()
    monkeypatch.setattr(db, "engine", con.engine)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker())
    con.engine.connect.side_effect = OSError("detalhes privados de teste")
    app = AppTest.from_string(
        "import streamlit as st\nfrom types import SimpleNamespace\n"
        "from faeg_app.virada import exigir_liberacao\n"
        "st.session_state['_conta_faeg']='teste'\n"
        "exigir_liberacao(SimpleNamespace(virada_faeg=True))\nst.success('Painel')"
    )
    app.secrets["migracao_manual"] = PREPARO
    app.run(timeout=10)
    assert not app.exception and not app.success and app.warning
    assert "privados" not in app.warning[0].value
    assert [b.label for b in app.button] == ["Verificar novamente", "Sair da conta"]
    con.engine.connect.side_effect = None
    con.engine.connect.return_value.__enter__.return_value = con
    app.button[0].click().run(timeout=10)
    assert not app.exception and not app.warning and app.success[0].value == "Painel"


@pytest.mark.parametrize("instante", [
    "2026-12-31T17:59:59", "2026-12-31T18:00:00",
    "2027-01-01T00:04:59", "2027-01-01T00:05:00", "2027-07-01T12:00:00",
])
def test_relogio_nao_libera_nem_interrompe(monkeypatch, instante):
    from datetime import datetime
    from faeg_app import horario
    agora = datetime.fromisoformat(instante).replace(tzinfo=horario.BRASILIA)
    monkeypatch.setattr(horario, "agora_local", lambda: agora)
    s = {"_conta_faeg": "alfa"}
    cfg = dict(PREPARO, liberada=False)
    con = conexao()
    prov = instalar(monkeypatch, con, s, {"migracao_manual": cfg})
    with pytest.raises(RuntimeError, match="bloqueio"):
        v.exigir_liberacao(prov)
    cfg["liberada"] = True
    v.exigir_liberacao(prov)
    monkeypatch.setattr(v, "_contrato_valido", lambda c: True)
    v.exigir_gravacao(con, s)
    cfg["liberada"] = False
    with pytest.raises(v.GravacaoBloqueada):
        v.exigir_gravacao(con, s)
