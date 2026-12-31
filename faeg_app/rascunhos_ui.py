"""Rascunho recuperável: formulário parcial sem criar viagem incompleta na DRE."""
from copy import deepcopy
import streamlit as st

from faeg_app import agenda, rotas
from faeg_app.rotas_ui import capturar_edicoes
from faeg_app.erros import informar_falha
from faeg_app.gravacao import confirmar, conferir, escrita, versao
from faeg_app.ambientes import sessao as SessionLocal
from database.models import RascunhoViagem
from database.rascunhos import abrir_rascunho, salvar_rascunho
from faeg_app.vinculos import CAMPOS, renovar_contexto


def ficha_para_rascunho(estado):
    # Callbacks sincronizam os widgets; este espelho cobre a última alteração
    # digitada imediatamente antes de clicar em salvar.
    capturar_edicoes(estado)
    form = deepcopy(estado["form_data"])
    for chave in form.keys() | agenda.ATRIBUTOS.keys():
        widget = f"w_{chave}"
        if chave != "saida_coleta_ref" and chave not in CAMPOS and chave not in rotas.VINCULO and widget in estado:
            form[chave] = estado[widget]
    form.pop("_contexto_coleta", None)
    form.pop("_revisao_execucao", None)
    return form


def salvar_rascunho_ativo():
    form = ficha_para_rascunho(st.session_state)
    try:
        with escrita(SessionLocal, st.session_state) as db:
            from faeg_app.recuperacao import consumir
            consumir(db, st.session_state)
            ativo = st.session_state.get("rascunho_ativo_id")
            if ativo:
                atual = db.get(RascunhoViagem, int(ativo), with_for_update=True)
                conferir(st.session_state.get("_base_rascunho"), versao(atual), "O rascunho")
            rid = salvar_rascunho(
                db, id_rascunho=ativo,
                titulo=f'{form.get("id_viagem_label") or "Novo frete"} — {form.get("ciclo_nome") or "Individual"}',
                form=form,
                saidas=st.session_state.get("saidas_provisorias", []),
                despesas=st.session_state.get("despesas_temp", []),
            )
            confirmar(db, st.session_state, operacao="rascunho", referencia=rid,
                      rascunho_ativo_id=rid, _copia=None, _recuperada=None,
                      _base_rascunho=versao(db.get(RascunhoViagem, rid)))
        from faeg_app.core import memorizar_ficha
        memorizar_ficha(st.session_state)
        st.toast("Rascunho salvo. Você poderá retomá-lo depois.", icon="✅")
        return True
    except ValueError as erro:
        st.warning(str(erro))
    except Exception:
        informar_falha("salvar o rascunho")


def retomar_rascunho(id_rascunho):
    from faeg_app.core import limpar_widgets_viagem
    with SessionLocal() as db:
        registro = db.get(RascunhoViagem, int(id_rascunho))
        if not registro:
            st.error("Rascunho não encontrado.")
            return
        try:
            form, saidas, despesas = abrir_rascunho(registro.conteudo_json)
        except (ValueError, TypeError):
            st.error("Não foi possível ler o rascunho. Confira os dados e os horários. "
                     "A ficha atual foi mantida.")
            return
    limpar_widgets_viagem()
    st.session_state["_base_rascunho"] = versao(registro)
    from faeg_app.core import situacao_operacional
    form["status_viagem"] = situacao_operacional(form.get("status_viagem"))
    renovar_contexto(form)
    st.session_state.pop("_pedido_coleta", None)
    st.session_state.pop("_pedido_execucao", None)
    st.session_state["_reler_cadastros"] = True
    st.session_state["form_data"] = form
    st.session_state["saidas_provisorias"] = saidas
    st.session_state.pop("edicao_despesa", None)
    st.session_state["despesas_temp"] = despesas
    st.session_state["rascunho_ativo_id"] = int(id_rascunho)
    st.session_state["viagem_ativa_id"] = 0
    st.session_state["loaded_viagem_id"] = 0
    from faeg_app.core import memorizar_ficha
    memorizar_ficha(st.session_state)
    st.session_state["menu_operacional_radio"] = "1. Frota FAEG"


def _pedir_retomada(codigo):
    from faeg_app.core import ha_edicao
    if ha_edicao(st.session_state):
        st.session_state["_troca_pendente"] = ("rascunho", codigo)
    else:
        retomar_rascunho(codigo)


def controles_rascunho(viagem_id):
    if viagem_id:
        return
    if st.button("Salvar rascunho", width="stretch", help="Guarde o preenchimento para continuar depois."):
        salvar_rascunho_ativo()
    with SessionLocal() as db:
        lista = db.query(RascunhoViagem).order_by(RascunhoViagem.atualizado_em.desc()).limit(40).all()
        opcoes = {r.id_rascunho: r.titulo for r in lista}
    if opcoes:
        with st.expander(f"Retomar rascunho ({len(opcoes)})"):
            selecionado = st.selectbox("Rascunho salvo", list(opcoes), format_func=opcoes.get, key="faeg_rascunho_selecionado")
            st.button("Retomar preenchimento", width="stretch", on_click=_pedir_retomada, args=(selecionado,))
