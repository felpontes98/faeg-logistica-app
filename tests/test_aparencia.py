"""O tema fica no navegador. O provedor continua responsável pela autenticação."""
from pathlib import Path
import tomllib

import pytest
from streamlit.testing.v1 import AppTest

from faeg_app import theme

RAIZ = Path(__file__).resolve().parents[1]


def test_rodapes_locais_sem_reenvio_dos_pngs_em_cada_interacao():
    css = theme.aparencia()
    arquivos = {f"rodape-{nome}.png" for nome in ("claro", "escuro")}
    pasta = RAIZ / "static"
    assert {arq.name for arq in pasta.iterdir()} == arquivos | {"logo_faeg.png"}
    assert (pasta / "logo_faeg.png").read_bytes() == (RAIZ / "assets" / "logo_faeg.png").read_bytes()
    for nome in arquivos:
        assert (pasta / nome).read_bytes().startswith(b"\x89PNG")
        assert f"./app/static/{nome}" in css
    assert "base64" not in css
    config = tomllib.loads((RAIZ / ".streamlit/config.toml").read_text(encoding="utf8"))
    assert config["server"]["enableStaticServing"] is True


def test_preferencia_visual_sem_dados_da_conta_ou_envio_de_formulario():
    html = theme.seletor()
    assert html.count('<button type="button"') == 3
    assert all(f'data-cor="{cor}"' in html for cor in ("claro", "escuro", "auto"))
    assert 'aria-pressed' in html and 'prefers-color-scheme: dark' in html
    assert html.count("localStorage.setItem(") == 1
    assert "localStorage.setItem(key, escolha)" in html
    assert not any(s in html for s in ("fetch(", "postMessage(", ".submit(", "document.cookie"))


@pytest.mark.parametrize("situacao", ["inicio", "negado", "expirado", "indisponivel", "sem_permissao"])
def test_acesso_nao_libera_a_operacao_por_causa_do_seletor(situacao):
    t = AppTest.from_string("""
import streamlit as st
from faeg_app.acesso import mostrar
mostrar(None, st.session_state.situacao, {"sub":"ficticio"})
""")
    t.session_state.situacao = situacao
    t.run()
    assert not t.exception
    html = [x.proto.body for x in t.get("html")]
    assert theme.seletor() in html and theme.aparencia() in html
    assert any(b.key == "acesso_google" for b in t.button) == (situacao == "inicio")
    assert all(b.key in {"acesso_google", "acesso_voltar"} for b in t.button)

@pytest.mark.parametrize("ambiente", ["producao", "homologacao"])
def test_marca_abre_barra_lateral_em_ambos_os_ambientes(ambiente):
    t = AppTest.from_string("""
import streamlit as st
from faeg_app import ambientes
from faeg_app.layout import render_cabecalho_lateral
from faeg_app.theme import aplicar_tema
aplicar_tema()
render_cabecalho_lateral()
ambientes.identificar()
ambientes.controle_troca()
""")
    t.session_state["_duplo_faeg"] = True
    t.session_state["_periodo_faeg"] = ambiente
    t.run()
    assert not t.exception
    itens = [x for x in t.sidebar if x.type in ("markdown", "html", "warning", "caption", "popover")]
    assert "sidebar-logo-img" in itens[0].value
    assert "./app/static/logo_faeg.png" in itens[0].value and "base64" not in itens[0].value
    assert sum(x.type == "markdown" and "sidebar-brand" in x.value for x in itens) == 1
    assert itens[1].type == "html" and itens[1].proto.body == theme.seletor()
    assert itens[2].type == ("warning" if ambiente == "homologacao" else "caption")
    assert itens[3].type == "popover"

@pytest.mark.parametrize("origem, destino", [("producao", "Testes"), ("homologacao", "Oficial")])
def test_troca_exige_nova_confirmacao_e_bloqueia_gravacao_pendente(origem, destino):
    t = AppTest.from_string("""
import streamlit as st
from faeg_app import ambientes
from faeg_app.gravacao import PENDENTE
st.session_state[PENDENTE] = {"codigo": "teste"}
if st.session_state.get("fechou"):
    ambientes._limpar_confirmacao("troca_confirma_" + st.session_state["_periodo_faeg"])
ambientes.controle_troca()
""")
    t.session_state["_duplo_faeg"] = True
    t.session_state["_conta_faeg"] = "ficticio"
    t.session_state["_periodo_faeg"] = origem
    t.run()
    assert not t.exception and t.button[0].disabled
    assert destino in t.button[0].label
    t.checkbox[0].check().run()
    assert not t.button[0].disabled
    t.button[0].click().run()
    assert not t.exception and t.session_state["_periodo_faeg"] == origem
    assert any("Conclua a operação" in aviso.value for aviso in t.warning)
    t.session_state["fechou"] = True
    t.run()
    assert not t.exception and t.button[0].disabled and not t.checkbox[0].value
