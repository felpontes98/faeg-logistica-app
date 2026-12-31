"""A operação permanece na origem após o cancelamento da virada automática."""
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker
from streamlit.testing.v1 import AppTest

from faeg_app import virada as v

ORIGEM = make_url("postgresql+psycopg://teste@db.example.invalid/neondb")


@pytest.mark.parametrize("hora", [
    v.PAUSA - v.timedelta(seconds=1), v.PAUSA, v.ABERTURA - v.timedelta(seconds=1),
    v.ABERTURA, v.ABERTURA + v.timedelta(days=90),
])
def test_sem_manutencao_e_sem_perda_do_formulario(monkeypatch, hora):
    import database.connection as db
    banco = MagicMock(url=ORIGEM)
    monkeypatch.setattr(db, "engine", banco)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker())
    monkeypatch.setattr(v, "agora", lambda: hora)
    assert v.fase(hora) == "origem"
    app = AppTest.from_string(
        "import streamlit as st\nfrom faeg_app.virada import exigir_liberacao\n"
        "st.session_state['_conta_faeg']='exemplo'\n"
        "st.session_state['edicao']='rascunho fictício'\n"
        "exigir_liberacao(None)\nst.success(st.session_state.edicao)"
    )
    app.secrets["ambiente"] = "ficticio"
    app.run(timeout=10)
    assert not app.exception and not app.error and not app.button
    assert app.success[0].value == "rascunho fictício"
    assert app.session_state["_periodo_faeg"] == "origem"
    assert app.session_state["_conta_faeg"] == "exemplo"
    banco.connect.assert_not_called()


def test_gravacao_atravessa_os_dois_horarios(monkeypatch):
    banco = create_engine("sqlite:///:memory:")
    monkeypatch.setattr(banco, "url", ORIGEM)
    monkeypatch.setattr(v.st, "secrets", {})
    fabrica = sessionmaker(bind=banco)
    v._instalar_protecao(fabrica)
    with fabrica() as sessao:
        sessao.execute(text("create table exemplo (id integer primary key)"))
        for hora in (v.PAUSA, v.ABERTURA):
            monkeypatch.setattr(v, "agora", lambda: hora - v.timedelta(seconds=1))
            sessao.execute(text("insert into exemplo default values"))
            monkeypatch.setattr(v, "agora", lambda: hora)
            sessao.commit()
        assert sessao.scalar(text("select count(*) from exemplo")) == 2


@pytest.mark.parametrize("destino,preparo", [
    ("faeg_producao_2027", {}), ("faeg_oficial", {}), ("outra", {}),
    ("neondb", {"virada_2027": {"banco": "outro"}}),
])
def test_banco_inesperado_ou_preparo_antigo_bloqueia_leitura_e_gravacao(monkeypatch, destino, preparo):
    import database.connection as db
    banco = MagicMock(url=ORIGEM.set(database=destino))
    monkeypatch.setattr(db, "engine", banco)
    monkeypatch.setattr(db, "SessionLocal", sessionmaker())
    monkeypatch.setattr(v.st, "secrets", preparo)
    monkeypatch.setattr(v.st, "session_state", {"_conta_faeg": "exemplo"})
    monkeypatch.setattr(v.st, "error", MagicMock())
    monkeypatch.setattr(v.st, "stop", MagicMock(side_effect=RuntimeError("bloqueio")))
    with pytest.raises(RuntimeError, match="bloqueio"):
        v.exigir_liberacao(None)
    banco.connect.assert_not_called()
    sessao = MagicMock()
    sessao.get_bind.return_value = banco
    with pytest.raises(RuntimeError, match="bloqueada"):
        v._proteger_gravacao(sessao)
    sessao.connection.assert_not_called()
