"""P0 da v1.3.8. Dados fictícios, sem login, rede externa ou banco permanente."""
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, inspect
from streamlit.testing.v1 import AppTest

from database.models import Base
from faeg_app import bootstrap, core, gravacao, painel, registros
from faeg_app.horario import BRASILIA
from tests.test_gravacao import fabrica


def test_indice_sqlite_integro():
    motor = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(motor)
    with motor.begin() as c:
        assert bootstrap.conferir_estrutura(inspect(c), Base.metadata.tables)
        c.exec_driver_sql("DROP INDEX ix_registros_gravacao_titular")
        assert not bootstrap.conferir_estrutura(inspect(c), Base.metadata.tables)
        c.exec_driver_sql("CREATE INDEX ix_registros_gravacao_titular ON registros_gravacao(destino)")
        assert not bootstrap.conferir_estrutura(inspect(c), Base.metadata.tables)
    motor.dispose()


def test_revogacao_nao_reutiliza_sucesso_e_pode_tentar_de_novo(monkeypatch, tmp_path):
    motor = create_engine("sqlite:///" + (tmp_path / "ficticio.db").as_posix())
    Base.metadata.create_all(motor)
    monkeypatch.setattr(bootstrap, "motor_atual", lambda: motor)
    bootstrap._verificar_colunas.clear()
    try:
        app = AppTest.from_string("""
import streamlit as st
from faeg_app.bootstrap import exigir_esquema_compativel
exigir_esquema_compativel()
st.success("Liberado")
""").run()
        assert app.success and not app.exception
        with motor.begin() as c:
            c.exec_driver_sql("DROP INDEX ix_registros_gravacao_titular")
        app.run()
        assert not app.success and not app.exception and "índice" in app.error[0].value
        with motor.begin() as c:
            c.exec_driver_sql("CREATE INDEX ix_registros_gravacao_titular ON registros_gravacao(titular)")
        app.button(key="verificar_estrutura").click().run()
        assert app.success and not app.error and not app.exception
    finally:
        bootstrap._verificar_colunas.clear()
        motor.dispose()


def test_falha_sem_detalhes_internos(monkeypatch):
    monkeypatch.setattr(bootstrap, "_verificar_colunas", Mock(side_effect=OSError("privado")))
    app = AppTest.from_string("""
import streamlit as st
from faeg_app.bootstrap import exigir_esquema_compativel
exigir_esquema_compativel()
st.success("Liberado")
""").run()
    assert not app.success and not app.exception
    assert "privado" not in app.error[0].value and "V024" in app.error[0].value


def test_hora_reflete_leitura_e_nao_rerun(monkeypatch, fabrica):
    t1 = datetime(2027, 1, 1, 23, 59, tzinfo=BRASILIA)
    t2 = datetime(2027, 1, 2, 0, 1, tzinfo=BRASILIA)
    relogio = Mock(side_effect=[t1, t2])
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    monkeypatch.setattr(core, "agora_local", relogio)
    gravacao.limpar_consultas()
    try:
        assert core.carregar_visao_operacional()[2] == t1
        assert core.carregar_visao_operacional()[2] == t1
        assert len(core.carregar_todas_viagens_consulta()[0]) == 1
        assert relogio.call_count == 1
        gravacao.limpar_consultas()
        assert core.carregar_visao_operacional()[2] == t2
    finally:
        gravacao.limpar_consultas()


def test_falha_na_carga_nao_apresenta_zero(monkeypatch):
    monkeypatch.setattr(painel, "exibir_copias", Mock())
    monkeypatch.setattr(painel, "carregar_visao_operacional", Mock(side_effect=OSError("privado")))
    app = AppTest.from_string("""
from types import SimpleNamespace
from faeg_app.painel import exibir_inicio
exibir_inicio(SimpleNamespace(viagem_sel_id=0, menu_itens=list(range(11))))
""").run()
    assert not app.exception
    assert "Indicadores indisponíveis" in app.warning[0].value
    assert "privado" not in app.warning[0].value
    assert not any("Última atualização" in x.value for x in app.caption)


def _historico():
    return AppTest.from_string("""
import streamlit as st
from faeg_app.painel import exibir_gravacoes
st.session_state["_conta_faeg"] = "titular-ficticio"
exibir_gravacoes()
""").run()


def test_consulta_vazia_e_indisponivel_sao_distintas(monkeypatch):
    monkeypatch.setattr(registros, "recentes", Mock(side_effect=[[], OSError("privado")]))
    app = _historico()
    assert "Nenhum protocolo" in app.info[0].value and not app.warning
    app.run()
    assert not app.info and not app.code and not app.exception
    assert "indisponível" in app.warning[0].value and "privado" not in app.warning[0].value


@pytest.mark.parametrize("estado", ["pendente", "confirmada", "desfeita"])
def test_protocolo_curto_e_horarios_distintos(monkeypatch, estado):
    item = SimpleNamespace(codigo="123abc456e" + "0" * 22, instante=datetime(2027, 1, 2, 2, 55),
                           operacao="receber", referencia=1)
    monkeypatch.setattr(registros, "recentes", Mock(return_value=[(item, estado)]))
    monkeypatch.setattr(registros, "por_protocolo", Mock(return_value=(item, estado)))
    monkeypatch.setattr(painel, "agora_local", lambda: datetime(2027, 1, 2, 0, 5, tzinfo=BRASILIA))
    app = _historico()
    assert not app.exception and len(app.code) == 1 and app.code[0].value == item.codigo[:10]
    assert bool(app.warning) == (estado == "pendente")
    assert any("01/01/2027 às 23:55" in x.value for x in app.caption)
    assert any("02/01/2027 às 00:05" in x.value for x in app.caption)
    app.text_input(key="busca_protocolo").set_value("123ABC456E")
    app.button[0].click().run()
    assert not app.exception and len(app.code) == 1 and app.code[0].value == item.codigo[:10]
    assert all(item.codigo not in str(x.value) for x in [*app.caption, *app.markdown, *app.warning])


def test_protocolo_pendente_para_copia():
    tela = Mock(session_state={gravacao.PENDENTE: {"codigo": "abcde12345" + "0" * 22}})
    gravacao.controles_pendencia(tela)
    tela.code.assert_called_once_with("abcde12345", language=None)
    assert "financeiro" in str(tela.caption.call_args_list)
