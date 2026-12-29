"""Configuração do tema e carregamento dos estilos institucionais da FAEG."""
from base64 import b64encode
from functools import lru_cache
from pathlib import Path

import streamlit as st


@lru_cache(maxsize=1)
def estilos():
    """Incorporar a fonte latina local uma vez por processo, sem recursos externos."""
    pasta = Path(__file__).resolve().parent.parent / "assets"
    css = (pasta / "faeg_styles.html").read_text(encoding="utf-8")
    dados = b64encode((pasta / "montserrat-latin.woff2").read_bytes()).decode("ascii")
    return css.replace("__MONTSERRAT_LATIN__", dados)


def aplicar_tema():
    st.markdown(estilos(), unsafe_allow_html=True)
