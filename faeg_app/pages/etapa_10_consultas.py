"""Etapa 10 — Consulta de fretes e ciclos do Sistema Web FAEG."""
import pandas as pd
import streamlit as st

from faeg_app.core import (
    OPCOES_ORIGEM_FRETE,
    OPCOES_SITUACAO_OPERACAO,
    _abrir_viagem_para_edicao,
    ha_edicao, pedir_modelo,
    carregar_todas_viagens_consulta,
    exibir_indicadores,
    fmt_brl,
    render_navegacao_rodape,
)
from faeg_app.relatorios_ui import baixar_selecao, escolher_periodo, hoje_local


TAMANHO_PAGINA = 50


def _pagina(filtradas, filtros):
    """Limita apenas tabela e ações. Os totais e o arquivo usam a seleção completa."""
    estado = st.session_state
    if estado.get("_consulta_filtros") != filtros:
        estado["_consulta_filtros"] = filtros
        estado.pop("consulta_pagina", None)
        estado.pop("sel_abrir_viagem_consulta", None)

    total = len(filtradas)
    if total <= TAMANHO_PAGINA:
        estado.pop("consulta_pagina", None)
        return filtradas
    paginas = (total + TAMANHO_PAGINA - 1) // TAMANHO_PAGINA
    opcoes = [*range(1, paginas + 1), 0]
    if estado.get("consulta_pagina", 1) not in opcoes:
        estado.pop("consulta_pagina", None)
    def rotulo(n):
        if not n:
            return f"Todos os {total} fretes"
        inicio = (n - 1) * TAMANHO_PAGINA + 1
        return f"{n} de {paginas} · {inicio}–{min(n * TAMANHO_PAGINA, total)}"

    coluna, nota = st.columns([1, 2], vertical_alignment="bottom")
    numero = coluna.selectbox("Página", opcoes, format_func=rotulo, key="consulta_pagina")
    nota.caption(f"Totais e Excel incluem os {total} fretes filtrados. "
                 "Para ordenar a lista inteira, escolha todos os fretes.")
    if not numero:
        return filtradas
    inicio = (numero - 1) * TAMANHO_PAGINA
    return filtradas[inicio:inicio + TAMANHO_PAGINA]


def render(ctx):
    MENU_ITENS = ctx.menu_itens

    st.markdown(
        """
            <div class="tab-header-wrap">
                <div class="tab-title"><i class="fa-solid fa-magnifying-glass-chart"></i> Consultas Gerais e Histórico</div>
                <span class="tab-step-pill">Etapa 10 de 11</span>
            </div>
            """,
        unsafe_allow_html=True,
    )

    from faeg_app.conferencia_ui import confirmar_troca
    confirmar_troca()
    todas_viagens, desp_detalhadas = carregar_todas_viagens_consulta()

    from faeg_app.roteiro_web import consultar, abrir
    if st.toggle("Roteiro do motorista",key="modo_roteiro",help="Ao ativar ou trocar de roteiro, o Geoapify recebe os endereços e o perfil para traçar o mapa. Desative para voltar aos filtros."):
        consultar(todas_viagens)
        return

    f1, f2, f3, f4 = st.columns([2.6, 1.3, 1.3, 1.4])
    with f1:
        termo_busca = st.text_input(
            "BUSCA GERAL",
            placeholder="Código, cliente, motorista, rota, ciclo ou NF-e",
            key="consulta_busca",
        )
    with f2:
        filtro_tipo_vg = st.selectbox(
            "TIPO DE VIAGEM",
            ["Todos", "Individual", "Ciclo"],
            key="consulta_tipo",
        )
    with f3:
        filtro_situacao = st.selectbox(
            "SITUAÇÃO",
            ["Todas"] + OPCOES_SITUACAO_OPERACAO,
            key="consulta_situacao",
        )
    with f4:
        filtro_origem = st.selectbox(
            "ORIGEM DE FRETE",
            ["Todas"] + OPCOES_ORIGEM_FRETE,
            key="consulta_origem",
        )

    periodo = escolher_periodo("consulta", hoje_local())
    if periodo is None:
        render_navegacao_rodape(9, MENU_ITENS)
        return
    st.caption(periodo.descricao)
    filtradas = [v for v in todas_viagens if periodo.inclui(v)]
    if termo_busca.strip():
        tb = termo_busca.strip().lower()
        filtradas = [
            v
            for v in filtradas
            if tb in v["codigo_viagem"].lower()
            or tb in v["cliente"].lower()
            or tb in v["cliente_fantasia"].lower()
            or tb in v["motorista"].lower()
            or tb in v["rota"].lower()
            or tb in v["ciclo"].lower()
            or tb in v["nfe"].lower()
            or tb in v["id_frete"].lower()
        ]
    if filtro_tipo_vg != "Todos":
        filtradas = [v for v in filtradas if v["tipo_viagem"] == filtro_tipo_vg]
    if filtro_situacao != "Todas":
        filtradas = [v for v in filtradas if v["status"] == filtro_situacao]
    filtro_financeiro = st.selectbox("Situação financeira", ["Todas"] + sorted({v.get("financeiro", "Sem recebimento") for v in todas_viagens}), key="consulta_financeiro")
    if filtro_financeiro != "Todas":
        filtradas = [v for v in filtradas if v.get("financeiro") == filtro_financeiro]
    if filtro_origem != "Todas":
        filtradas = [v for v in filtradas if v["origem_frete"] == filtro_origem]

    tot_rec_f = sum(v["receita_base"] for v in filtradas)
    tot_desp_f = sum(v["total_despesas"] for v in filtradas)
    tot_res_f = sum(v["resultado_liquido"] for v in filtradas)
    possui_fretes_ciclo = any(v["tipo_viagem"] == "Ciclo" for v in filtradas)
    tot_recebido_f = sum(v["total_recebido"] for v in filtradas)
    saldos_consulta_validos = all(v["saldo_a_receber"] is not None for v in filtradas)
    tot_saldo_f = sum(v["saldo_a_receber"] or 0 for v in filtradas)

    exibir_indicadores(
        [
            ("Viagens Filtradas", len(filtradas)),
            ("Receita Consolidada", fmt_brl(tot_rec_f)),
            ("Despesas dos Fretes", fmt_brl(tot_desp_f)),
            ("Saldo antes dos custos compartilhados" if possui_fretes_ciclo
             else "Resultado Operacional Parcial", fmt_brl(tot_res_f), "destaque"),
        ],
        colunas=4,
    )
    exibir_indicadores(
        [
            ("Recebido de Fato (Fretes Filtrados)", fmt_brl(tot_recebido_f)),
            ("Saldo a Receber", fmt_brl(tot_saldo_f) if saldos_consulta_validos else "Conferir financeiro legado", "destaque"),
        ],
        colunas=2,
    )
    st.caption(
        "Os indicadores filtrados por frete não incluem despesas compartilhadas do ciclo. "
        "Para a visão operacional com esses custos, consulte o Fechamento por Ciclo na Etapa 9."
    )

    canceladas = [v for v in filtradas if v.get("status") == "Cancelada"]
    if canceladas:
        st.info(f"{len(canceladas)} cancelada(s) fora da cobrança. "
                f"Recebimentos para conferir já incluídos no caixa: "
                f"{fmt_brl(sum(v['total_recebido'] for v in canceladas))}.")
    visiveis = _pagina(filtradas, (periodo, termo_busca.strip().lower(), filtro_tipo_vg,
                                      filtro_situacao, filtro_financeiro, filtro_origem))
    if not filtradas:
        st.info("Nenhuma viagem encontrada para os filtros aplicados.")
    else:
        df_cons = pd.DataFrame(
            [
                {
                    "Código": v["codigo_viagem"],
                    "ID Frete": v["id_frete"],
                    "Saída de Coleta": v.get("saida_coleta", "-"),
                    "Situação operacional": v["status"],
                    "Motivo do cancelamento": v.get("motivo_cancelamento") or "-",
                    "Situação financeira": v.get("financeiro"),
                    "Tipo": v["tipo_viagem"],
                    "Ciclo": v["ciclo"],
                    "Cliente": v["cliente"],
                    "ID do cliente": v["id_cliente"],
                    "Data da operação": v.get("data_operacao"),
                    "Data da coleta": v.get("data_coleta"),
                    "Data da entrega": v.get("data_entrega"),
                    "Conferência cadastral": v["alerta_historico"] or "-",
                    "Justificativa": v.get("justificativa_semelhanca") or "-",
                    "Motorista": v["motorista"],
                    "Origem": v["rota_origem"] or "-",
                    "Destino": v["rota_destino"] or "-",
                    "Receita": fmt_brl(v["receita_base"]),
                    "Recebido de Fato": fmt_brl(v["total_recebido"]),
                    "Saldo a Receber": fmt_brl(v["saldo_a_receber"]) if v["saldo_a_receber"] is not None else "Conferir legado",
                    "Despesas": fmt_brl(v["total_despesas"]),
                    "Saldo parcial (sem custos comuns)": fmt_brl(v["resultado_liquido"]),
                }
                for v in visiveis
            ]
        )
        st.dataframe(df_cons, width="stretch", hide_index=True)

        st.markdown('<div class="sec-subtitle">Abrir Viagem para Visualizar ou Editar</div>', unsafe_allow_html=True)
        ac1, ac2, ac3 = st.columns([2.6, 1.3, 1.7], vertical_alignment="bottom")
        opcoes_abrir = {
            v["id_viagem"]: f"{v['codigo_viagem']} — {v['cliente']} ({v['rota']})" for v in visiveis
        }
        if st.session_state.get("sel_abrir_viagem_consulta") not in opcoes_abrir:
            st.session_state.pop("sel_abrir_viagem_consulta", None)
        with ac1:
            vg_escolhida_abrir = st.selectbox(
                "SELECIONE A VIAGEM",
                options=list(opcoes_abrir.keys()),
                format_func=lambda x: opcoes_abrir[x],
                key="sel_abrir_viagem_consulta",
            )
        selecionada = next((v for v in visiveis if v["id_viagem"] == vg_escolhida_abrir), None)
        if selecionada and selecionada.get("alerta_historico"):
            aviso = selecionada["alerta_historico"]
            if aviso.startswith("Legado"):
                st.caption(aviso)
            else:
                st.warning(aviso + ". Confira os dados atuais e a rota salva antes de editar.")
        with ac2:
            st.button(
                "Editar viagem",
                key="btn_editar_viagem_consulta",
                width="stretch",
                on_click=_abrir_viagem_para_edicao,
                args=(vg_escolhida_abrir, "1. Frota FAEG"),
            )
        with ac3:
            descricao = (f"{periodo.descricao} | Tipo: {filtro_tipo_vg} | Situação: {filtro_situacao} | "
                         f"Financeiro: {filtro_financeiro} | Origem: {filtro_origem} | "
                         f"Busca: {termo_busca.strip() or 'Todas'}")
            baixar_selecao(filtradas, desp_detalhadas, descricao, "Consultas")
        st.caption("O Excel inclui apenas os fretes filtrados e suas movimentações. "
                   "A base completa fica na exportação separada da etapa 9.")

        if selecionada:
            st.button("Ver roteiro do motorista",icon=":material/route:",on_click=abrir,
                      args=(vg_escolhida_abrir,),disabled=selecionada["status"]=="Cancelada",
                      help="Traça o mapa das paradas salvas pelo Geoapify.")

        editando = ha_edicao(st.session_state)
        st.button("Usar como modelo", key="consulta_modelo", on_click=pedir_modelo,
                  args=(vg_escolhida_abrir,), disabled=editando or not selecionada or selecionada["status"] == "Cancelada")
        if editando:
            st.caption("Salve a edição ou guarde o rascunho atual para iniciar outra ficha.")
        else:
            st.caption("Reutiliza contratante, destino, sugestão de coleta e características da carga. "
                       "Revise os locais atuais. Não copia documentos, datas, pagamentos, saídas ou anexos.")

    render_navegacao_rodape(9, MENU_ITENS)
