"""Regressão de paginação, filtros e carregamento sob demanda, sem banco remoto."""
from unittest.mock import Mock

from streamlit.testing.v1 import AppTest


def test_pagina_reinicia_ao_filtrar_e_nao_reduz_a_selecao():
    tela = AppTest.from_string("""
import streamlit as st
from faeg_app.pages.etapa_10_consultas import _pagina
s = st.session_state
todos = list(range(s.get("total", 101)))
s["exibidos"] = _pagina(todos, (s.get("busca", ""),))
s["total_filtrado"] = len(todos)
""", default_timeout=15).run()
    estado = tela.session_state
    assert not tela.exception
    assert estado["exibidos"] == list(range(50))
    tela.selectbox(key="consulta_pagina").set_value(3).run()
    assert estado["exibidos"] == [100]
    assert estado["total_filtrado"] == 101
    estado["total"] = 90
    tela.run()
    assert estado["exibidos"] == list(range(50))
    tela.selectbox(key="consulta_pagina").set_value(0).run()
    assert estado["exibidos"] == list(range(90))
    estado["busca"] = "outro"
    estado["sel_abrir_viagem_consulta"] = 81
    tela.run()
    assert estado["exibidos"] == list(range(50))
    assert "sel_abrir_viagem_consulta" not in estado
    estado["total"] = 50
    tela.run()
    assert not tela.exception and not tela.selectbox
    assert estado["exibidos"] == list(range(50))


def test_excel_so_no_clique_com_toda_a_selecao(monkeypatch):
    from faeg_app import relatorios_ui as ui

    gerar = Mock(return_value=b"excel")
    baixar = Mock()
    monkeypatch.setattr(ui, "excel_selecao", gerar)
    monkeypatch.setattr(ui.st, "download_button", baixar)
    monkeypatch.setattr(ui, "nome_download", lambda nome: "TESTE_" + nome)
    viagens = [{"id_viagem": i} for i in range(80)]
    despesas = [{"id_viagem": 79}]
    ui.baixar_selecao(viagens, despesas, "Ciclo de teste", "Consultas")
    gerar.assert_not_called()
    opcoes = baixar.call_args.kwargs
    assert opcoes["file_name"].startswith("TESTE_FAEG_Consultas_")
    assert opcoes["on_click"] == "ignore"
    assert opcoes["data"]() == b"excel"
    gerar.assert_called_once_with(viagens, despesas, "Ciclo de teste")


def test_relatorios_abre_so_a_aba_pedida_e_preserva_filtro(monkeypatch):
    import streamlit as st
    from faeg_app.pages import etapa_09_relatorios as pagina

    chamadas = []

    def painel(hoje):
        chamadas.append("painel")
        st.selectbox("Tipo", ["Todos", "Ciclo"], key="bi_filtro_tipo")

    monkeypatch.setattr(pagina, "_painel", painel)
    monkeypatch.setattr(pagina, "_viagem_ativa", lambda *args: chamadas.append("viagem"))
    monkeypatch.setattr(pagina, "_ciclos", lambda: chamadas.append("ciclos"))
    monkeypatch.setattr(pagina, "_conferencia", lambda: chamadas.append("conferencia"))
    monkeypatch.setattr(pagina, "exibir_caixa", lambda *args: chamadas.append("caixa"))
    monkeypatch.setattr(pagina, "exibir_agenda", lambda *args: chamadas.append("agenda"))
    monkeypatch.setattr(pagina, "render_navegacao_rodape", lambda *args: None)
    ler = Mock(return_value=([], []))
    monkeypatch.setattr(pagina, "carregar_todas_viagens_consulta", ler)
    tela = AppTest.from_string("""
from types import SimpleNamespace
from faeg_app.pages.etapa_09_relatorios import render
render(SimpleNamespace(menu_itens=[]))
""", default_timeout=15).run()
    assert not tela.exception and chamadas == ["viagem"]
    tela.session_state["rel_aba"] = "Painel Geral"
    tela.run()
    tela.selectbox(key="bi_filtro_tipo").set_value("Ciclo").run()
    ler.assert_not_called()
    tela.session_state["_abrir_agenda"] = True
    tela.run()
    ler.assert_called_once_with()
    tela.session_state["rel_aba"] = "Painel Geral"
    tela.run()
    assert not tela.exception
    assert chamadas == ["viagem", "painel", "painel", "agenda", "painel"]
    assert tela.selectbox(key="bi_filtro_tipo").value == "Ciclo"
