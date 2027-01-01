"""Etapa 5 — Dados e horários de coleta do Sistema Web FAEG."""
from html import escape

import streamlit as st
from faeg_app.observacoes import aviso
from faeg_app.modelos_frete import conferir_acesso
from faeg_app import formatacao as fmt

from faeg_app import coleta
from faeg_app.agenda_ui import painel_horarios
from faeg_app.core import (
    formatar_rotulo_local,
    get_campo,
    render_navegacao_rodape,
)
from faeg_app.vinculos_ui import painel_execucao, selecionar_local
from faeg_app.rotas_ui import painel_rota, previa_local


def render(ctx):
    MENU_ITENS = ctx.menu_itens
    clientes_db = ctx.clientes_db
    locais_db = ctx.locais_db

    st.markdown(
        """
            <div class="tab-header-wrap">
                <div class="tab-title"><i class="fa-solid fa-location-arrow"></i> Local de Coleta (Origem)</div>
                <span class="tab-step-pill">Etapa 5 de 11</span>
            </div>
            """,
        unsafe_allow_html=True,
    )

    cli_map_local = {c["id_cliente"]: c for c in clientes_db}
    loc_ops = {0: "Selecione um local cadastrado..."}
    for l in locais_db:
        loc_ops[l["id_local"]] = formatar_rotulo_local(l, cli_map_local)

    col_atual = get_campo("col_id", 0)
    idx_col = list(loc_ops.keys()).index(col_atual) if col_atual in loc_ops else 0

    col_sel = st.selectbox(
        "BASE / EMPRESA CADASTRADA (COLETA) *",
        options=list(loc_ops.keys()),
        index=idx_col,
        format_func=lambda x: loc_ops[x],
        key="w_col_id",
        on_change=selecionar_local,
        args=("w_col_id", get_campo("_contexto_coleta"), locais_db),
    )
    col_obj = next((l for l in locais_db if l["id_local"] == col_sel), None)
    aviso(col_obj, "Local de coleta")

    if col_obj:
        st.caption(coleta.relacao_local(get_campo("cli_id"), col_obj, cli_map_local))
    conferir_acesso(st, col_obj)
    previa_local("col", col_sel, col_obj)
    if col_obj and (col_obj.get("contato_portaria") or col_obj.get("restricao_horario")):
        st.markdown(
            f"""
                <div class="cliente-coleta-banner">
                    <strong>Portaria / Contato:</strong> {escape(fmt.telefone(col_obj.get('contato_portaria') or '-'))}
                    &nbsp;|&nbsp; <strong>Restrição de Horário:</strong> {escape(str(col_obj.get('restricao_horario') or 'Não há restrição'))}
                </div>
                """,
            unsafe_allow_html=True,
        )

    painel_execucao(ctx)
    painel_rota("rota_origem")
    painel_horarios(ctx, 5)

    render_navegacao_rodape(4, MENU_ITENS)
