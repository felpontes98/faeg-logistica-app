"""Visão diária da operação. Só fretes salvos entram nas contagens e no financeiro."""
import streamlit as st

from faeg_app.agenda_recebimentos import montar_agenda
from faeg_app.core import (
    _abrir_viagem_para_edicao, _mudar_aba_callback, carregar_todas_viagens_consulta,
    exibir_indicadores, ha_edicao,
)
from faeg_app.filtros import nome_cliente
from faeg_app.gravacao import limpar_consultas
from faeg_app.recebimentos import moeda
from faeg_app.recuperacao_ui import exibir_copias
from faeg_app.relatorios_ui import hoje_local


def resumo_do_dia(viagens, hoje):
    tarefas = []
    transporte = 0
    for v in viagens:
        if v["status"] not in ("Planejada", "Em Transporte") or v.get("entregue"):
            continue
        transporte += int(v["status"] == "Em Transporte")
        for campo, feito in (("coleta", v.get("coletado") or v["status"] == "Em Transporte"),
                             ("entrega", v.get("entregue"))):
            dia = v.get("data_" + campo)
            if feito or not dia or dia > hoje:
                continue
            hora = v.get("hora_prevista_" + campo)
            tarefas.append(dict(dia=dia, hora=hora.strftime("%H:%M") if hora else "",
                                tipo=campo, id=v["id_viagem"], codigo=v["codigo_viagem"],
                                cliente=nome_cliente(v), local=v.get(campo, "-")))
    tarefas.sort(key=lambda x: (x["dia"], x["hora"] or "24:00", x["id"], x["tipo"]))
    financeiro = {}
    for p in montar_agenda(viagens, hoje):
        financeiro[p.situacao] = financeiro.get(p.situacao, 0) + p.aberto
    return tarefas, transporte, financeiro


def _agenda(destino):
    st.session_state["_abrir_agenda"] = True
    _mudar_aba_callback(destino)


def exibir_inicio(ctx):
    hoje = hoje_local()
    menu = ctx.menu_itens
    estado = st.session_state
    estado["_ultima_etapa"] = 0
    st.markdown('<div class="tab-header-wrap"><div class="tab-title">'
                '<i class="fa-solid fa-calendar-day" aria-hidden="true"></i> Painel operacional</div>'
                f'<span class="tab-step-pill">{hoje:%d/%m/%Y}</span></div>', unsafe_allow_html=True)
    em_edicao = bool(ctx.viagem_sel_id or estado.get("rascunho_ativo_id") or ha_edicao(estado))
    a, b, c = st.columns(3)
    a.button("Continuar ficha" if em_edicao else "Nova viagem", type="primary", key="inicio_ficha",
             width="stretch", on_click=_mudar_aba_callback,
             args=(menu[estado.get("_etapa_ficha", 1) - 1] if em_edicao else menu[0],))
    b.button("Consultar fretes", key="inicio_consultas", width="stretch",
             on_click=_mudar_aba_callback, args=(menu[9],))
    c.button("Atualizar painel", key="inicio_atualizar", width="stretch", on_click=limpar_consultas)
    exibir_copias(menu)
    viagens, _ = carregar_todas_viagens_consulta()
    tarefas, transporte, valores = resumo_do_dia(viagens, hoje)
    coletas = sum(t["dia"] == hoje and t["tipo"] == "coleta" for t in tarefas)
    entregas = sum(t["dia"] == hoje and t["tipo"] == "entrega" for t in tarefas)
    anteriores = len(tarefas) - coletas - entregas
    exibir_indicadores([("Coletas de hoje", coletas), ("Entregas de hoje", entregas),
                        ("Em transporte", transporte), ("Datas anteriores", anteriores)], colunas=4)

    with st.container(border=True):
        st.markdown("#### Paradas pendentes")
        if tarefas:
            st.caption("Hoje e datas anteriores, em horário de Brasília. Uma viagem pode ter duas paradas.")
            st.dataframe([{"Data": t["dia"].strftime("%d/%m/%Y"), "Hora": t["hora"] or "—",
                           "Parada": t["tipo"].capitalize(), "Viagem": t["codigo"],
                           "Contratante": t["cliente"], "Local": t["local"]} for t in tarefas],
                         hide_index=True, width="stretch")
            opcoes = {(t["id"], t["tipo"]): t for t in tarefas}
            def rotulo(opcao):
                t = opcoes[opcao]
                return f"{t['codigo']} · {t['tipo'].capitalize()} · {t['cliente']}"
            coluna, acao = st.columns([3, 1], vertical_alignment="bottom")
            selecionado = coluna.selectbox("Parada a consultar", list(opcoes), format_func=rotulo,
                                          key="inicio_parada")
            codigo, tipo = selecionado
            destino = menu[4 if tipo == "coleta" else 5]
            acao.button("Abrir parada", key="inicio_abrir", width="stretch",
                        on_click=_mudar_aba_callback if codigo == ctx.viagem_sel_id else _abrir_viagem_para_edicao,
                        args=(destino,) if codigo == ctx.viagem_sel_id else (codigo, destino))
        else:
            st.info("Nenhuma coleta ou entrega pendente com data até hoje.")

    with st.container(border=True):
        st.markdown("#### Recebimentos em aberto")
        revisar = valores.get("Sem data", 0) + valores.get("Conferir parcela", 0)
        exibir_indicadores([("Vencido", moeda(valores.get("Vencido", 0))),
                            ("Vence hoje", moeda(valores.get("Vence hoje", 0)), "destaque"),
                            ("A vencer", moeda(valores.get("A vencer", 0))),
                            ("Sem data ou a conferir", moeda(revisar))], colunas=4)
        st.caption("Somente fretes salvos. Cancelados e valores sem divisão confiável por frete "
                   "ficam fora da cobrança. Atualize para conferir lançamentos de outra sessão.")
        st.button("Abrir agenda de recebimentos", key="inicio_agenda", on_click=_agenda, args=(menu[8],))
