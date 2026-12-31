"""Avisos e ações de conferência da viagem em edição."""
import streamlit as st

from faeg_app.ambientes import sessao as SessionLocal
from database.models import Viagem
from faeg_app import conferencia
from faeg_app.core import _mudar_aba_callback, carregar_recebimentos_viagem, formatar_rotulo_cliente
from faeg_app.recebimentos import centavos, moeda
from faeg_app.formatacao import documento


def frota(ctx):
    form = st.session_state["form_data"]
    motorista = next((m for m in ctx.motoristas_db if m["id_motorista"] == form.get("mot_id")), None)
    veiculo = next((v for v in ctx.veiculos_db if v["id_veiculo"] == form.get("vei_id")), None)
    outros = []
    ref = form.get("saida_coleta_ref") or ""
    if veiculo and ref.startswith("s:") and ref[2:].isdigit():
        with SessionLocal() as db:
            candidatos = db.query(Viagem).filter_by(
                id_saida_coleta=int(ref[2:]), id_veiculo=veiculo["id_veiculo"])
            outros = [dict(peso_kg=v.peso_bruto_kg, volume_m3=v.volume_m3)
                      for v in candidatos if v.id_viagem != ctx.viagem_sel_id and v.status_viagem != "Cancelada"]
    for aviso in conferencia.avisos_frota(form, motorista, veiculo, outros):
        st.warning(aviso)


def contratante(ctx, novo):
    form = st.session_state["form_data"]
    anterior = form.get("_cli_salvo") or form.get("_cli_anterior")
    st.caption("O contratante responde pelo pagamento. Para entregar em uma filial, altere só o destino na etapa 6.")
    if not anterior or anterior == novo:
        return

    def identificar(codigo):
        ficha = next((c for c in ctx.clientes_db if c["id_cliente"] == codigo), None)
        if not ficha:
            return "Sem seleção" if not codigo else f"Cadastro nº {codigo} indisponível"
        return f"#{codigo} · {formatar_rotulo_cliente(ficha)} · {documento(ficha.get('cnpj_cpf'))}"

    ativos = [r for r in carregar_recebimentos_viagem(ctx.viagem_sel_id) if not r["cancelado"]]
    total = sum(centavos(r["valor_recebido"]) for r in ativos)
    negociado = centavos(form.get("_valor_salvo", form.get("valor_negociado")))
    st.warning("Há recebimentos ativos. A troca do contratante está bloqueada." if ativos else
               "Confira a troca de contratante e confirme a coleta antes de salvar.")
    st.text(f"Anterior · {identificar(anterior)}\nNovo · {identificar(novo)}")
    st.caption(f"Negociado anteriormente {moeda(negociado)} · Recebido {moeda(total)} "
               f"em {len(ativos)} lançamento(s) · Diferença {moeda(negociado-total)}")


def fechamento(ctx, resumo, ciclo_id):
    form = st.session_state["form_data"]
    if form.get("status_viagem") != "Concluída":
        return
    with SessionLocal() as db:
        outros = conferencia.demais_leituras(db, ciclo_id, ctx.viagem_sel_id)
    por_etapa = {}
    for numero, mensagem in conferencia.pendencias(form, resumo, outros):
        por_etapa.setdefault(numero, []).append(mensagem)
    if por_etapa:
        st.warning("Antes de concluir, revise os itens abaixo. A quitação é independente do fechamento.")
        for etapa, mensagens in sorted(por_etapa.items()):
            st.write(" ".join(mensagens))
            st.button("Revisar · " + ctx.menu_itens[etapa-1], key=f"pendencia_{etapa}",
                      on_click=_mudar_aba_callback, args=(ctx.menu_itens[etapa-1],))
    else:
        st.caption("Conferência operacional sem pendências. O saldo financeiro continua em acompanhamento.")


def confirmar_troca():
    from faeg_app.core import resolver_troca
    alvo = st.session_state.get("_troca_pendente")
    if not alvo:
        return
    destino = f"o frete de ID {alvo[0]}" if alvo[0] else "uma nova viagem"
    if alvo[0] == "rascunho":
        destino = f"o rascunho nº {alvo[1]}"
    st.warning(f"Há alterações não salvas. Como deseja continuar antes de abrir {destino}?")
    st.button("Continuar editando", key="troca_continuar", on_click=resolver_troca, args=("continuar",))
    if not st.session_state.get("viagem_ativa_id") and not st.session_state.get("edicao_despesa"):
        st.button("Guardar rascunho e abrir", key="troca_guardar", on_click=resolver_troca, args=("guardar",))
    st.button("Descartar alterações e abrir", key="troca_descartar", on_click=resolver_troca, args=("descartar",))
