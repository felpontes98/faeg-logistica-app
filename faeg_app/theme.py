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


@lru_cache(maxsize=1)
def formatacao():
    pasta = Path(__file__).resolve().parents[1] / "assets"
    return "\n".join((pasta / nome).read_text(encoding="utf-8")
                     for nome in ("formatacao.js", "celular.js"))


@lru_cache(maxsize=1)
def aparencia():
    """Recursos locais compartilhados pelas telas de entrada e pela operação."""
    pasta = Path(__file__).resolve().parents[1] / "assets"
    css = (pasta / "aparencia.css").read_text(encoding="utf-8")
    return "<style>" + css + "</style>"


@lru_cache(maxsize=1)
def seletor():
    opcoes = (("claro", "Claro"), ("escuro", "Escuro"), ("auto", "Automático"))
    botoes = "".join(
        f'<button type="button" data-cor="{modo}" title="{nome}" aria-label="{nome}">'
        f'<span>{nome}</span></button>'
        for modo, nome in opcoes
    )
    js = (Path(__file__).resolve().parents[1] / "assets" / "aparencia.js").read_text(encoding="utf-8")
    return (f'<div class="faeg-aparencia" role="group" aria-label="Aparência">{botoes}</div>'
            f'<script>{js}</script>')


def controle_aparencia():
    # HTML estático, sem interpolação de fichas, credenciais ou conteúdo de usuários.
    st.html(aparencia())
    st.html(seletor(), unsafe_allow_javascript=True)


def aplicar_tema():
    st.markdown(estilos(), unsafe_allow_html=True)
    # Somente o arquivo estático da aplicação. Nunca interpolar dados do usuário.
    st.html(f"<script>{formatacao()}</script>", unsafe_allow_javascript=True)
