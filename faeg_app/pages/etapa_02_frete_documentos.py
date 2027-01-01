"""Etapa 2 — Fretes, carga, documentos e saídas operacionais do Sistema Web FAEG."""
import streamlit as st

from faeg_app.core import (
    get_campo,
    render_navegacao_rodape,
    sync_campo,
    to_float,
    to_int,
)
from database.identificacao_fretes import previsualizar_frete
from faeg_app.rotas_ui import campo_rota, painel_rota, revisar_historico
from faeg_app.peso_ui import painel_peso


def render(ctx):
    MENU_ITENS = ctx.menu_itens

    st.markdown(
        """
            <div class="tab-header-wrap">
                <div class="tab-title"><i class="fa-solid fa-file-invoice"></i> Frete, Carga e Documentos</div>
                <span class="tab-step-pill">Etapa 2 de 11</span>
            </div>
            """,
        unsafe_allow_html=True,
    )

    from faeg_app.roteiro_web import abrir
    if ctx.viagem_sel_id:
        st.button("Ver roteiro do motorista",icon=":material/route:",on_click=abrir,args=(ctx.viagem_sel_id,),
                  help="Abre o frete salvo em Consultas Gerais. Alterações ainda não salvas ficam fora do roteiro.")

    f1, f2, f3, f4 = st.columns([1.1, 1.3, 1.6, 1.6])
    with f1:
        st.text_input(
            "ID DO FRETE" if ctx.viagem_sel_id else "ID PROVISÓRIO",
            value=get_campo("id_frete", "") or previsualizar_frete(get_campo("id_viagem_label", "")),
            help="O número é confirmado ao salvar a viagem e pode mudar se outra viagem for salva antes.",
            disabled=True,
            key="w_id_frete",
        )
    with f2:
        tipos_frete_ops = ["Dedicado", "Complemento", "Fracionado", "Retorno", "Transferência"]
        tf_atual = get_campo("tipo_frete", "Dedicado")
        st.selectbox(
            "TIPO DE FRETE",
            tipos_frete_ops,
            index=tipos_frete_ops.index(tf_atual) if tf_atual in tipos_frete_ops else 0,
            key="w_tipo_frete",
            on_change=sync_campo,
            args=("w_tipo_frete", "tipo_frete"),
        )
    with f3:
        campo_rota("rota_origem", "Ex: Suzano/SP")
    with f4:
        campo_rota("rota_destino", "Ex: Rio de Janeiro/RJ")
    painel_rota("rota_origem")
    painel_rota("rota_destino")
    revisar_historico()
    # A operação física é lançada uma só vez, tanto no Individual como no Ciclo.
    from views.percurso_etapa2 import render_percurso
    render_percurso(ctx)

    # Informações históricas permanecem disponíveis sem pedir novo preenchimento.
    if any(to_float(get_campo(c, 0)) for c in
           ("km_rota", "km_saida_entre_coletas", "km_retorno_operacional", "odo_ini", "odo_fin")):
        with st.expander("Consultar KM e odômetros antigos do frete", expanded=False):
            st.caption("Registros anteriores à organização por saídas. Não são somados aos novos percursos.")
            st.write({
                "KM rota (histórico)": get_campo("km_rota", 0),
                "KM saída / coletas (histórico)": get_campo("km_saida_entre_coletas", 0),
                "KM retorno (histórico)": get_campo("km_retorno_operacional", 0),
                "Odômetro inicial (histórico)": get_campo("odo_ini", 0),
                "Odômetro final (histórico)": get_campo("odo_fin", 0),
            })

    st.markdown('<div class="sec-subtitle">Detalhes da Carga</div>', unsafe_allow_html=True)
    c1, c2, c3 = st.columns([2.4, 1.0, 1.0])
    with c1:
        st.text_input(
            "TIPO DE MATERIAL",
            value=get_campo("tipo_material", ""),
            placeholder="Ex: Bobinas, Paletes, Peças",
            key="w_tipo_material",
            on_change=sync_campo,
            args=("w_tipo_material", "tipo_material"),
        )
    with c2:
        st.number_input(
            "QT VOLUMES",
            min_value=0,
            step=1,
            value=to_int(get_campo("qt_volumes", 0)),
            key="w_qt_volumes",
            on_change=sync_campo,
            args=("w_qt_volumes", "qt_volumes"),
        )
    with c3:
        st.number_input(
            "VOLUME (M³)",
            min_value=0.0,
            step=1.0,
            format="%.2f",
            value=to_float(get_campo("volume_m3", 0.0)),
            key="w_volume_m3",
            on_change=sync_campo,
            args=("w_volume_m3", "volume_m3"),
        )
    painel_peso()
    from faeg_app.conferencia_ui import frota
    frota(ctx)
    from faeg_app.roteiro_ui import painel
    painel(ctx)

    st.markdown('<div class="sec-subtitle">Documentos Fiscais</div>', unsafe_allow_html=True)
    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.text_input(
            "NF-E / CARGA",
            value=get_campo("nfe", ""),
            placeholder="Número da NF-e",
            key="w_nfe",
            on_change=sync_campo,
            args=("w_nfe", "nfe"),
        )
    with d2:
        st.text_input(
            "CT-E (CONHECIMENTO)",
            value=get_campo("cte", ""),
            placeholder="Número do CT-e",
            key="w_cte",
            on_change=sync_campo,
            args=("w_cte", "cte"),
        )
    with d3:
        st.text_input(
            "MDF-E (MANIFESTO)",
            value=get_campo("mdfe", ""),
            placeholder="Número do MDF-e",
            key="w_mdfe",
            on_change=sync_campo,
            args=("w_mdfe", "mdfe"),
        )
    with d4:
        st.text_input(
            "CIOT",
            value=get_campo("ciot", ""),
            placeholder="Código CIOT",
            key="w_ciot",
            on_change=sync_campo,
            args=("w_ciot", "ciot"),
        )

    render_navegacao_rodape(1, MENU_ITENS)
