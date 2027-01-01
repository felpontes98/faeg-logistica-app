"""Avisos de uso interno. Nunca interpretar a nota como HTML ou Markdown."""
from html import escape

import streamlit as st


def aviso(registro, rotulo):
    nota = ((registro or {}).get("observacao_interna") or "").strip()
    if nota:
        st.html(
            '<div role="note" style="border-left:3px solid #d99c2a;border-radius:5px;'
            'background:var(--alert-bg, #fff5dc);color:var(--alert-ink, #684309);padding:9px 12px;line-height:1.5;'
            'overflow-wrap:anywhere;font-size:13px"><b>' + escape(rotulo)
            + ' · Nota interna</b><br><span style="white-space:pre-wrap">'
            + escape(nota) + '</span></div>'
        )


def selecionado(lista, campo, valor, rotulo):
    if valor:
        aviso(next((r for r in lista if r.get(campo) == valor), None), rotulo)
