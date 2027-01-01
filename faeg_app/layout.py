"""Barra lateral, navegação e cabeçalho institucional do Sistema Web FAEG."""
from html import escape

import streamlit as st

from faeg_app.core import (
    calcular_proximo_codigo_viagem, carregar_recebimentos_viagem,
    formatar_rota_exibicao, get_campo, salvar_viagem_completa,
    situacao_financeira_por_recebimentos,
)
from faeg_app import peso, rotas
from faeg_app.agenda_ui import resumo_lateral


def _pedir_nova_viagem():
    from faeg_app.core import _abrir_viagem_para_edicao
    _abrir_viagem_para_edicao(0, "1. Frota FAEG")


def render_cabecalho_lateral():
    """A marca e a base ativa identificam a sessão antes dos controles."""
    from faeg_app import ambientes
    from faeg_app.theme import controle_aparencia

    with st.sidebar:
        # A mesma URL usada na entrada permite ao navegador reaproveitar a marca.
        st.markdown(
            '<div class="sidebar-brand"><img src="./app/static/logo_faeg.png" '
            'class="sidebar-logo-img" alt="FAEG" width="172" height="69" /></div>',
            unsafe_allow_html=True,
        )
    ambientes.identificar()
    with st.sidebar:
        controle_aparencia()


def render_sidebar(ctx):
    """Retorna aba ativa, próximo código e a lista de etapas."""
    viagens_db = ctx.viagens_db
    viagem_sel_id = ctx.viagem_sel_id
    with st.sidebar:
        prox_cod_sidebar = calcular_proximo_codigo_viagem(viagens_db)
        cod_ativo_sidebar = get_campo("id_viagem_label", prox_cod_sidebar)
        from faeg_app.core import _mudar_aba_callback, ha_edicao
        tag_modo_sidebar = "Nova viagem" if viagem_sel_id == 0 else "Viagem em edição"
        if not st.session_state.get("menu_operacional_radio") and not viagem_sel_id:
            if st.session_state.get("rascunho_ativo_id") or ha_edicao(st.session_state):
                tag_modo_sidebar = "Ficha em andamento"
            else:
                tag_modo_sidebar, cod_ativo_sidebar = "Painel inicial", ""

        consulta = st.session_state.get("menu_operacional_radio") == "10. Consultas Gerais"
        if consulta:
            tag_modo_sidebar, cod_ativo_sidebar = "Consulta de fretes", ""
        st.markdown(
            f"""
        <div class="sidebar-active-trip-card">
            <div class="sidebar-active-trip-tag">{tag_modo_sidebar}{'<br><small>Código provisório</small>' if cod_ativo_sidebar and not viagem_sel_id else ''}</div>
            <div class="sidebar-active-trip-code">{escape(str(cod_ativo_sidebar))}</div>
        </div>
        """,
            unsafe_allow_html=True,
        )

        if st.session_state.get("menu_operacional_radio"):
            st.button("Painel inicial", key="inicio_faeg", width="stretch",
                      on_click=_mudar_aba_callback, args=(None,))
        if viagem_sel_id != 0 and not consulta:
            st.button(
                "＋ Iniciar nova viagem",
                type="secondary",
                width="stretch",
                on_click=_pedir_nova_viagem,
            )

        MENU_ITENS = [
            "1. Frota FAEG",
            "2. Frete e Docs",
            "3. Cliente",
            "4. Negociação / Pgto",
            "5. Coleta (Origem)",
            "6. Entrega (Destino)",
            "7. Despesas de Viagem",
            "8. Fechamento Final",
            "9. Relatórios / Exportar",
            "10. Consultas Gerais",
            "11. Cadastros Gerais",
        ]
        # Após limpar a sessão, o navegador ainda pode ter o botão da base
        # anterior marcado. Enviar explicitamente a seleção vazia ao painel.
        if "menu_operacional_radio" not in st.session_state:
            st.session_state["menu_operacional_radio"] = None
        aba_ativa = st.radio(
            "Menu Operacional",
            MENU_ITENS, index=None,
            key="menu_operacional_radio",
            label_visibility="collapsed",
        )

        st.markdown('<div class="sidebar-separator"></div>', unsafe_allow_html=True)

        from faeg_app.rascunhos_ui import controles_rascunho
        from faeg_app.conferencia_ui import confirmar_troca
        if aba_ativa != MENU_ITENS[9]:
            confirmar_troca()
        if aba_ativa != MENU_ITENS[8]:
            st.session_state.pop("_abrir_agenda", None)
        if aba_ativa == MENU_ITENS[9]:
            from faeg_app.versao import identificacao
            st.caption("A consulta não altera o frete. Para gravar, abra a ficha em edição.")
            st.caption(identificacao())
            return aba_ativa, prox_cod_sidebar, MENU_ITENS
        from faeg_app.recuperacao_ui import preferencias
        preferencias()
        if not aba_ativa:
            from faeg_app.versao import identificacao
            st.caption(identificacao())
            return None, prox_cod_sidebar, MENU_ITENS
        controles_rascunho(viagem_sel_id)

        form = st.session_state["form_data"]
        if form.get("_rota_legada") or any(
            form.get(chave) and rotas.estado(form, campo).get("pendencia")
            for campo, chave in rotas.VINCULO.items()
        ):
            st.warning("Rota pendente. Confira a etapa 2 antes de concluir.")

        resumo_lateral(ctx, aba_ativa, MENU_ITENS)
        if aba_ativa != MENU_ITENS[1] and peso.conferir(form).pendente:
            from faeg_app.core import _mudar_aba_callback
            st.warning("Peso pendente de confirmação na etapa 2.")
            st.button("Revisar peso", key="revisar_peso", on_click=_mudar_aba_callback, args=(MENU_ITENS[1],))
        if st.button("Salvar Viagem", type="primary", width="stretch", key=f"salvar_viagem_{viagem_sel_id}",
                     disabled=bool(viagem_sel_id and st.session_state.get("_conflito_frete"))):
            salvar_viagem_completa(viagem_sel_id, viagens_db)
        # A gravação acima pode ter detectado um conflito nesta mesma execução.
        if viagem_sel_id and st.session_state.get("_conflito_frete"):
            st.caption("Sua edição continua na tela. Copie o que deseja manter antes de reabrir.")
            if st.button("Descartar minha edição e reabrir o frete", key="recuperar_frete"):
                if st.session_state.get("_copia"):
                    st.session_state["_excluir_ao_trocar"] = st.session_state["_copia"]
                st.session_state["loaded_viagem_id"] = None
                st.rerun()
        revisao = st.session_state.get("_rever_contrato")
        if revisao and revisao[0][0] == viagem_sel_id:
            st.caption(revisao[1])
            if st.button("Conferi os valores e confirmo a alteração", key="confirmar_contrato"):
                salvar_viagem_completa(viagem_sel_id, viagens_db, confirmacao=revisao[0])
        proposta = st.session_state.get("_rever_novo_frete")
        if not viagem_sel_id and proposta:
            codigos = ", ".join(codigo or str(i) for i, codigo in proposta[-1])
            st.caption(f"Confira o contratante, o percurso e o valor nos fretes {codigos}.")
            motivo = st.text_input("Por que este frete é distinto?", max_chars=200,
                                   key=f"justificar_frete_{hash(proposta)}")
            if st.button("Conferi e quero salvar outro frete", key="confirmar_frete_distinto",
                         disabled=not motivo.strip()):
                salvar_viagem_completa(0, viagens_db, confirmacao=proposta, justificativa=motivo)
        from faeg_app.versao import identificacao
        st.caption(identificacao())

    return aba_ativa, prox_cod_sidebar, MENU_ITENS


def render_top_context(ctx):
    """Apresenta a identificação e os indicadores operacionais e financeiros do frete."""
    clientes_db = ctx.clientes_db
    motoristas_db = ctx.motoristas_db
    viagem_sel_id = ctx.viagem_sel_id
    prox_cod_sidebar = ctx.prox_cod_sidebar
    cli_obj_ctx = next((c for c in clientes_db if c["id_cliente"] == get_campo("cli_id", 0)), None)
    cli_nome_ctx = (
        f"{cli_obj_ctx['razao_social']}"
        + (f" ({cli_obj_ctx['nome_fantasia']})" if cli_obj_ctx.get("nome_fantasia") else "")
        if cli_obj_ctx
        else "Não selecionado"
    )
    mot_nome_ctx = next(
        (m["nome_completo"] for m in motoristas_db if m["id_motorista"] == get_campo("mot_id", 0)),
        "Não selecionado",
    )
    rota_ctx = (
        formatar_rota_exibicao(get_campo("rota_origem", ""), get_campo("rota_destino", ""))
        or "Rota não definida"
    )
    status_ctx = get_campo("status_viagem", "Planejada")
    id_label_ctx = get_campo("id_viagem_label", prox_cod_sidebar)
    status_financeiro_ctx = None
    if viagem_sel_id != 0:
        recebimentos_ctx = carregar_recebimentos_viagem(viagem_sel_id)
        total_recebido_ctx = sum(r["valor_recebido"] for r in recebimentos_ctx if not r["cancelado"])
        status_financeiro_ctx = situacao_financeira_por_recebimentos(
            get_campo("valor_negociado", 0.0), total_recebido_ctx
        )

    texto_principal_ctx = "Conferir legado" if get_campo("legado_pendente", False) else status_financeiro_ctx or "Sem recebimento"
    if status_ctx == "Cancelada" or get_campo("_cancelada_salva", False):
        from faeg_app.controle_financeiro import EM_REVISAO
        texto_principal_ctx = EM_REVISAO
    classe_financeira_ctx = " ctx-badge--paid" if texto_principal_ctx == "Pagamento Quitado" else ""
    texto_operacional_ctx = f"Operação: {status_ctx}"

    st.markdown(
        f"""
    <div class="top-context-bar">
        <div class="ctx-item">
            <span class="ctx-label">{'Viagem' if viagem_sel_id else 'Viagem provisória'}</span>
            <span class="ctx-val">{escape(str(id_label_ctx))}</span>
        </div>
        <div class="ctx-item">
            <span class="ctx-label">Contratante</span>
            <span class="ctx-val">{escape(str(cli_nome_ctx))}</span>
        </div>
        <div class="ctx-item">
            <span class="ctx-label">Motorista</span>
            <span class="ctx-val">{escape(str(mot_nome_ctx))}</span>
        </div>
        <div class="ctx-item">
            <span class="ctx-label">Rota</span>
            <span class="ctx-val">{escape(str(rota_ctx))}</span>
        </div>
        <div class="ctx-status-group">
            <span class="ctx-badge{classe_financeira_ctx}">{escape(texto_principal_ctx)}</span>
            <span class="ctx-operation-note">{escape(texto_operacional_ctx)}</span>
        </div>
    </div>
    """,
        unsafe_allow_html=True,
    )

    ctx.cli_nome_ctx = cli_nome_ctx
    ctx.id_label_ctx = id_label_ctx
    ctx.mot_nome_ctx = mot_nome_ctx
    ctx.status_ctx = status_ctx
