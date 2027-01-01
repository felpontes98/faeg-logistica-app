"""Etapa 6 — Dados e horários de entrega do Sistema Web FAEG."""
from html import escape

import streamlit as st
from faeg_app.observacoes import aviso
from faeg_app.modelos_frete import conferir_acesso
from faeg_app import formatacao as fmt

from faeg_app.agenda_ui import painel_horarios
from faeg_app.rotas_ui import painel_rota, previa_local
from faeg_app.core import (
    formatar_rotulo_local,
    get_campo,
    on_local_select_change,
    render_navegacao_rodape,
)


def render(ctx):
    MENU_ITENS = ctx.menu_itens
    clientes_db = ctx.clientes_db
    locais_db = ctx.locais_db

    st.markdown(
        """
            <div class="tab-header-wrap">
                <div class="tab-title"><i class="fa-solid fa-flag-checkered"></i> Local de Entrega (Destino)</div>
                <span class="tab-step-pill">Etapa 6 de 11</span>
            </div>
            """,
        unsafe_allow_html=True,
    )

    cli_map_local = {c["id_cliente"]: c for c in clientes_db}
    loc_ops = {0: "Selecione um local cadastrado..."}
    for l in locais_db:
        loc_ops[l["id_local"]] = formatar_rotulo_local(l, cli_map_local)

    ent_atual = get_campo("ent_id", 0)
    idx_ent = list(loc_ops.keys()).index(ent_atual) if ent_atual in loc_ops else 0

    ent_sel = st.selectbox(
        "BASE / EMPRESA CADASTRADA (ENTREGA) *",
        options=list(loc_ops.keys()),
        index=idx_ent,
        format_func=lambda x: loc_ops[x],
        key="w_ent_id",
        on_change=on_local_select_change,
        args=(locais_db,),
    )
    ent_obj = next((l for l in locais_db if l["id_local"] == ent_sel), None)
    aviso(ent_obj, "Local de entrega")

    conferir_acesso(st, ent_obj)
    previa_local("ent", ent_sel, ent_obj)
    if ent_obj and (ent_obj.get("contato_portaria") or ent_obj.get("restricao_horario")):
        st.markdown(
            f"""
                <div class="cliente-coleta-banner">
                    <strong>Portaria / Contato:</strong> {escape(fmt.telefone(ent_obj.get('contato_portaria') or '-'))}
                    &nbsp;|&nbsp; <strong>Restrição de Horário:</strong> {escape(str(ent_obj.get('restricao_horario') or 'Não há restrição'))}
                </div>
                """,
            unsafe_allow_html=True,
        )

    painel_rota("rota_destino")
    painel_horarios(ctx, 6)

    render_navegacao_rodape(5, MENU_ITENS)
