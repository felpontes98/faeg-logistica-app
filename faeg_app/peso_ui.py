"""Entrada explícita de peso total ou por volume na etapa 2."""
import streamlit as st

from faeg_app import peso
from faeg_app.core import sync_campo


def _restaurar():
    form = st.session_state["form_data"]
    peso.restaurar(form)
    for campo in ("peso_base", "peso_informado_kg"):
        st.session_state["w_" + campo] = form[campo]


def _confirmar(assinatura):
    estado = st.session_state
    form = estado["form_data"]
    for campo in ("peso_base", "peso_informado_kg", "qt_volumes"):
        if "w_" + campo in estado:
            form[campo] = estado["w_" + campo]
    if not peso.confirmar(form, assinatura):
        st.toast("Os valores mudaram. Confira a nova proposta.")


def painel_peso():
    form = st.session_state["form_data"]
    if "peso_informado_kg" not in form and "peso_base" not in form:
        peso.restaurar(form)
    base = form.get("peso_base")
    valor = peso.numero(form.get("peso_informado_kg"))
    a, b, c = st.columns([1.4, 1.1, 1.6])
    a.selectbox("BASE DO PESO", peso.BASES, index=peso.BASES.index(base) if base in peso.BASES else None,
                placeholder="Total ou por volume?", key="w_peso_base",
                on_change=sync_campo, args=("w_peso_base", "peso_base"))
    b.number_input("PESO INFORMADO (KG)", min_value=0., max_value=float(peso.MAXIMO_KG),
                   value=float(valor) if valor is not None and 0 <= valor <= peso.MAXIMO_KG else None,
                   step=0.01, format="%.3f", placeholder="Peso em kg", key="w_peso_informado_kg",
                   on_change=sync_campo, args=("w_peso_informado_kg", "peso_informado_kg"))
    atual = peso.numero(form.get("peso_kg"))
    c.metric("PESO BRUTO CONFIRMADO", peso.kg(atual) if atual and 0 < atual <= peso.MAXIMO_KG else "Sem peso")
    st.caption("Use o peso por volume somente se todos tiverem o mesmo peso. "
               "Para lotes diferentes, informe o total da carga.")
    proposta = peso.conferir(form)
    if proposta.calculo:
        st.write(proposta.calculo)
    if proposta.pendente:
        st.warning(proposta.aviso)
        confirmar, cancelar = st.columns(2)
        if proposta.total is not None:
            confirmar.button("Confirmar peso total", key="w_confirmar_peso",
                             on_click=_confirmar, args=(proposta.assinatura,), type="primary")
        cancelar.button("Descartar proposta", key="w_descartar_peso", on_click=_restaurar)
