"""Visão diária da operação. Só fretes salvos entram nas contagens e no financeiro."""
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from faeg_app.ambientes import motor_atual
from faeg_app import escala, registros
from faeg_app.horario import agora_local, em_brasilia

from faeg_app.agenda_recebimentos import montar_agenda
from faeg_app.core import (
    _abrir_viagem_para_edicao, _mudar_aba_callback, carregar_visao_operacional,
    exibir_indicadores, ha_edicao,
)
from faeg_app.filtros import nome_cliente
from faeg_app.gravacao import exibir_protocolo, limpar_consultas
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


def _exibir_registro(item, situacao, *, copiar=False):
    titulo = registros.OPERACOES.get(item.operacao, "Operação")
    alvo = ""
    if item.referencia and situacao == "confirmada":
        tipo = {"receber": "Viagem", "cancelar_recebimento": "Viagem", "saida": "Viagem",
                "conjunto": "Conjunto", "cancelar_conjunto": "Conjunto", "consumo": "Veículo"}
        alvo = f" · {tipo.get(item.operacao, 'ID')} {item.referencia}"
    st.markdown(f"**{registros.SITUACOES[situacao]}** · {titulo}{alvo}")
    st.caption(f"{em_brasilia(item.instante):%d/%m/%Y às %H:%M:%S} · Protocolo {item.codigo[:10]}")
    if copiar:
        exibir_protocolo(st, item.codigo)


def exibir_gravacoes():
    if not st.session_state.get("_conta_faeg"):
        return
    try:
        itens = registros.recentes(motor_atual(), st.session_state)
    except (SQLAlchemyError, OSError):
        st.warning("Consulta de gravações indisponível. Não repita o lançamento. "
                   "Atualize o painel e confira o histórico com o responsável.")
        return
    consulta = agora_local()
    pendente = any(situacao == "pendente" for _, situacao in itens)
    if pendente:
        st.warning("Gravação em conferência. Não repita o lançamento. Atualize o painel para consultar novamente. "
                   "Se persistir, avise o responsável da operação ou, para pagamentos e despesas, o financeiro.")
    with st.expander("Minhas gravações", expanded=pendente):
        st.caption(f"Histórico consultado em {consulta:%d/%m/%Y às %H:%M:%S} · Brasília")
        if not itens:
            st.info("Nenhum protocolo encontrado nesta conta. Confira o histórico antes de repetir uma operação.")
        st.caption("Últimas 10 operações e pendências desta conta · horário de Brasília. "
                   "Confirmada indica que a operação foi gravada. Desfeita indica que não foi concluída. "
                   "Confira o histórico antes de repetir.")
        with st.form("consulta_protocolo", border=False):
            protocolo = st.text_input("Protocolo", placeholder="10 caracteres", key="busca_protocolo")
            buscar = st.form_submit_button("Consultar protocolo")
        if buscar:
            try:
                item, situacao = registros.por_protocolo(motor_atual(), st.session_state, protocolo)
                _exibir_registro(item, situacao, copiar=True)
            except ValueError as erro:
                st.warning(str(erro))
            except (SQLAlchemyError, OSError):
                st.warning("Consulta indisponível. Não repita o lançamento.")
            st.divider()
        for posicao, (item, situacao) in enumerate(itens):
            _exibir_registro(item, situacao, copiar=not buscar and (posicao == 0 or situacao == "pendente"))


def exibir_revisao(ctx, viagens, saidas):
    grupos = escala.conferir(viagens, saidas, agora_local())
    ativos = {k: v for k, v in grupos.items() if v}
    if not ativos:
        st.caption("Sem pendências de saída, escala, data ou janela nos registros consultados.")
        return
    with st.container(border=True):
        st.markdown("#### Revisar operação")
        st.caption("  ·  ".join(f"{k} ({len(v)})" for k, v in ativos.items()))
        if grupos["Escalas a conferir"]:
            st.caption("Datas coincidentes sugerem revisão. Confira os horários antes de mudar a escala.")
        if grupos["Janelas em risco"]:
            st.caption("Confira horários incompatíveis, janelas vencidas ou com até uma hora restante.")
        grupos_abertos = list(ativos)
        grupo = st.selectbox("Pendência", grupos_abertos, key="inicio_grupo_revisao")
        itens = ativos[grupo]
        col, acao = st.columns([3, 1], vertical_alignment="bottom")
        item = col.selectbox("Registro a conferir", itens, format_func=lambda x: x[2],
                            key="inicio_item_" + grupo)
        ident, etapa, _ = item
        destino = ctx.menu_itens[etapa - 1]
        atual = ident == ctx.viagem_sel_id
        acao.button(f"Abrir etapa {etapa}", key="inicio_revisar", width="stretch", disabled=not ident,
                    on_click=_mudar_aba_callback if atual else _abrir_viagem_para_edicao,
                    args=(destino,) if atual else (ident, destino))
        if not ident:
            st.caption("Sem frete ativo vinculado. Confira a saída no fechamento do ciclo.")
        if len(itens) > 1:
            with st.expander("Ver lista completa"):
                for _, _, texto in itens:
                    st.text(texto)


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
    exibir_gravacoes()
    try:
        viagens, _, leitura, saidas = carregar_visao_operacional()
    except (SQLAlchemyError, OSError):
        st.warning("Indicadores indisponíveis. Atualize o painel para consultar os fretes e os saldos.")
        return
    st.caption(f"Última atualização dos fretes e saldos em {leitura:%d/%m/%Y às %H:%M:%S} · Brasília")
    tarefas, transporte, valores = resumo_do_dia(viagens, hoje)
    coletas = sum(t["dia"] == hoje and t["tipo"] == "coleta" for t in tarefas)
    entregas = sum(t["dia"] == hoje and t["tipo"] == "entrega" for t in tarefas)
    anteriores = len(tarefas) - coletas - entregas
    exibir_indicadores([("Coletas de hoje", coletas), ("Entregas de hoje", entregas),
                        ("Em transporte", transporte), ("Datas anteriores", anteriores)], colunas=4)

    exibir_revisao(ctx, viagens, saidas)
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
