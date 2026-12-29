"""Horários das etapas 5 e 6, com revisão acessível de qualquer etapa."""
from datetime import timedelta

import streamlit as st

from faeg_app import agenda
from faeg_app.core import _mudar_aba_callback, sync_campo


def resumo_lateral(ctx, aba, menu):
    form = st.session_state["form_data"]
    alertas = agenda.conferir_locais(form, ctx.locais_db)
    if not alertas:
        return
    if any(a.bloqueia for a in alertas):
        if any(a.codigo == "sem_data" and a.bloqueia for a in alertas):
            st.error("Informe as datas de coleta e entrega antes de concluir.")
        else:
            st.error("Corrija os horários antes de concluir.")
    else:
        st.warning("Há horários para conferir.")
    for etapa, nome in ((5, "coleta"), (6, "entrega")):
        destino = menu[etapa - 1]
        if destino != aba and any(a.etapa == etapa for a in alertas):
            st.button(f"Revisar {nome}", key=f"revisar_agenda_{etapa}",
                      on_click=_mudar_aba_callback, args=(destino,))


def _horario(coluna, titulo, campo, form):
    chave = f"w_{campo}"
    coluna.time_input(titulo, value=form.get(campo), step=timedelta(minutes=5),
                      key=chave, on_change=sync_campo, args=(chave, campo))


def _data_da_coleta(dias, original):
    form = st.session_state["form_data"]
    if form.get("data_coleta") == original and form.get("data_entrega") is None:
        valor = original + timedelta(days=dias)
        st.session_state["w_data_entrega"] = form["data_entrega"] = valor
        st.session_state["_focar_previsao_entrega"] = True


def _focar_previsao():
    # O botão de data desaparece assim que a data é preenchida. Só nessa ação,
    # devolver o foco a um campo editável, sem pressionar teclas ou acionar botões.
    st.html("""
        <script>
        (() => {
          let tentativas = 0;
          const focar = () => {
            const ativo = document.activeElement;
            if (ativo && ativo !== document.body &&
                !ativo.closest('.st-key-usar_data_coleta,.st-key-usar_dia_seguinte')) return;
            const caixa = document.querySelector('.st-key-w_hora_plan_ent');
            const campo = caixa && caixa.querySelector(
              '[role=spinbutton]:not([aria-disabled=true]),input:not([type=hidden]):not(:disabled)');
            if (campo && campo.getClientRects().length) {
              campo.focus({preventScroll: true});
              campo.scrollIntoView({block: 'center'});
            } else if (++tentativas < 20) requestAnimationFrame(focar);
          };
          requestAnimationFrame(focar);
        })();
        </script>
    """, unsafe_allow_javascript=True)


def _resumo(form, etapa):
    nome, sufixo = ("coleta", "col") if etapa == 6 else ("entrega", "ent")
    data = form.get(f"data_{nome}")
    previsto = form.get(f"hora_plan_{sufixo}")
    real = form.get(f"hora_real_{sufixo}")
    if not any(v is not None for v in (data, previsto, real)):
        return
    partes = [nome.capitalize(), data.strftime("%d/%m/%Y") if data else "data pendente"]
    if previsto is not None:
        partes.append(f"prevista às {agenda.hora(previsto)}")
    if real is not None:
        partes.append(f"real às {agenda.hora(real)}")
    st.caption(" · ".join(partes))


def painel_horarios(ctx, etapa):
    form = st.session_state["form_data"]
    nome, sufixo = ("coleta", "col") if etapa == 5 else ("entrega", "ent")
    st.markdown(f'<div class="sec-subtitle">Horários de {nome}</div>', unsafe_allow_html=True)
    _resumo(form, etapa)
    data, prevista, real = st.columns([1.2, 1, 1])
    campo = f"data_{nome}"
    chave = f"w_{campo}"
    st.session_state.setdefault(chave, form.get(campo))
    data.date_input(f"DATA DE {nome.upper()}", value=None, format="DD/MM/YYYY",
                    key=chave, on_change=sync_campo, args=(chave, campo))
    _horario(prevista, "HORA PLANEJADA", f"hora_plan_{sufixo}", form)
    _horario(real, "HORA REAL", f"hora_real_{sufixo}", form)
    if etapa == 6:
        if st.session_state.pop("_focar_previsao_entrega", False):
            _focar_previsao()
        coleta = form.get("data_coleta")
        if coleta and form.get("data_entrega") is None:
            mesma, seguinte = st.columns(2)
            mesma.button("Usar data da coleta", key="usar_data_coleta", on_click=_data_da_coleta,
                         args=(0, coleta))
            seguinte.button("Usar dia seguinte", key="usar_dia_seguinte", on_click=_data_da_coleta,
                            args=(1, coleta))
        st.markdown("**Janela de entrega contratada**")
        inicio, fim = st.columns(2)
        _horario(inicio, "INÍCIO DA JANELA", "janela_entrega_inicio", form)
        _horario(fim, "FIM DA JANELA", "janela_entrega_fim", form)
        st.caption("Use horários do mesmo dia. Sem janela contratada, deixe os dois campos vazios.")
    for aviso in agenda.conferir_locais(form, ctx.locais_db):
        if aviso.etapa == etapa or aviso.codigo in {"datas", "ordem_plan", "ordem_real"}:
            mostrar = st.error if aviso.bloqueia else st.warning
            mostrar(aviso.texto)
