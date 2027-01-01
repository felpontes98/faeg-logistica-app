"""Cadastro único das saídas na Etapa 2, para individual e ciclo.

Nunca soma KM de fretes; uma saída pertence à operação física, independentemente
quantos serviços comerciais compartilhem o veículo e o percurso.
"""
from faeg_app.horario import hoje_local
from uuid import uuid4

import streamlit as st
from faeg_app import formatacao as fmt

from faeg_app.erros import informar_falha
from faeg_app.gravacao import confirmar, conferir, escrita, versao, proteger, Conflito

from faeg_app.ambientes import sessao as SessionLocal
from database.models import Viagem, SaidaOperacional
from database.identificacao_fretes import ciclo_existente_unico
from database.saidas_operacionais import consultar_saidas, resumo_saidas, salvar_saida, validar_saida
from faeg_app import saida_coleta
from faeg_app.core import get_campo


def _escolher_saida():
    estado = st.session_state
    saida_coleta.escolher(estado["form_data"], estado["w_saida_coleta_ref"])


def _as_float(value):
    return float(value or 0)


def _obter_contexto(viagem_id, tipo_viagem, nome_ciclo):
    """Localiza a operação sem vincular ciclos homônimos por aproximação."""
    with SessionLocal() as db:
        if viagem_id:
            viagem = db.get(Viagem, viagem_id)
            ciclo = viagem.ciclo if viagem else None
            if tipo_viagem == "Ciclo" and ciclo and ciclo.nome_operacao.strip().casefold() != (nome_ciclo or "").strip().casefold():
                raise ValueError("Salve a mudança de ciclo antes de editar as saídas.")
        elif tipo_viagem == "Ciclo":
            ciclo = ciclo_existente_unico(db, nome_ciclo)
        else:
            ciclo = None
        if ciclo is None:
            return None, [], []
        cid = ciclo.id_ciclo
        saidas = consultar_saidas(db, cid)
        saidas_info = [{
            "id": s.id_saida,
            "_versao": versao(s),
            "descricao": s.descricao,
            "id_veiculo": s.id_veiculo,
            "id_motorista": s.id_motorista,
            "data_inicio": s.data_inicio,
            "data_fim": s.data_fim,
            "odometro_inicial": s.odometro_inicial,
            "odometro_final": s.odometro_final,
            "km_saida_coletas": _as_float(s.km_saida_coletas),
            "km_rota_principal": _as_float(s.km_rota_principal),
            "km_retorno_base": _as_float(s.km_retorno_base),
            "km_planejado_manual": _as_float(s.km_planejado_manual),
            "km_planejado_exibido": sum(_as_float(t.km_planejado) for t in s.trechos) if s.trechos else _as_float(s.km_planejado_manual),
            "tem_trechos_legados": bool(s.trechos),
            "observacoes": s.observacoes or "",
        } for s in saidas]
        fretes_por_saida = {
            s.id_saida: [(v.codigo_viagem or f"V{v.id_viagem}", v.id_frete_externo or "—")
                         for v in s.fretes_coletados]
            for s in saidas
        }
        return cid, saidas_info, fretes_por_saida


def validar_preenchimento_saida(item):
    validar_saida({
        "descricao": item.get("descricao"),
        "data_inicio": item.get("data_inicio"),
        "data_fim": item.get("data_fim"),
        "odometro_inicial": item.get("odometro_inicial"),
        "odometro_final": item.get("odometro_final"),
        "km_planejado_manual": item.get("km_planejado_manual"),
    })
    if not item.get("id_veiculo"):
        raise ValueError("Selecione o veículo na Etapa 1 antes de registrar a saída.")
    componentes = ("km_saida_coletas", "km_rota_principal", "km_retorno_base")
    if any(_as_float(item.get(k)) < 0 for k in componentes):
        raise ValueError("Os três campos de KM planejado devem ser positivos ou zero.")
    if item.get("odometro_final") and not item.get("odometro_inicial"):
        raise ValueError("Preencha o odômetro inicial antes de informar a chegada à base.")
    if item.get("data_fim") and not item.get("data_inicio"):
        raise ValueError("Informe a data de saída antes de informar a chegada.")
    return True


def _exibir_resumo(saidas, *, rascunho=False):
    if not saidas:
        st.caption("Nenhuma saída cadastrada. Registre a primeira saída abaixo.")
        return
    linhas = []
    for n, s in enumerate(saidas, 1):
        inicio = s.get("odometro_inicial")
        fim = s.get("odometro_final")
        linhas.append({
            "Saída": f"{n:02d}",
            "Finalidade": s.get("descricao"),
            "KM planejado": round(_as_float(s.get("km_planejado_exibido", s.get("km_planejado_manual"))), 2),
            "Odômetro inicial": inicio or "—",
            "Odômetro final": fim or "—",
            "KM real": (fim - inicio) if inicio and fim else "Em andamento",
        })
    st.dataframe(fmt.tabela(linhas), hide_index=True, width="stretch")
    st.caption("Todas as saídas pertencem à mesma operação; não é necessário cadastrá-las novamente nos outros fretes do ciclo.")


@proteger
def render_percurso(ctx):
    """Apresenta as saídas da operação no ponto natural de preenchimento."""
    st.markdown('<div class="sec-subtitle">Saídas operacionais, KM e odômetros</div>', unsafe_allow_html=True)
    tipo = get_campo("tipo_viagem", "Individual")
    st.caption(
        "O preenchimento é igual para Individual e Ciclo. Cada saída começa na base e termina "
        "quando o veículo retorna. Em ciclos, várias coletas e fretes podem compartilhar a mesma saída. "
        "Os quilômetros serão contabilizados uma única vez."
    )
    try:
        cid, salvas, fretes_por_saida = _obter_contexto(
            ctx.viagem_sel_id, tipo, get_campo("ciclo_nome", "")
        )
    except ValueError as exc:
        st.warning(str(exc))
        return
    provisoria = st.session_state.setdefault("saidas_provisorias", []) if not ctx.viagem_sel_id else []
    saidas = salvas + provisoria
    ids_salvos = {s["id"] for s in salvas}
    _exibir_resumo(saidas, rascunho=not bool(cid))
    if cid and fretes_por_saida:
        with st.expander("Fretes vinculados às saídas", expanded=False):
            for n, saida in enumerate(saidas, 1):
                fretes = fretes_por_saida.get(saida["id"], [])
                resumo = ", ".join(f"{fv} ({interno})" for interno, fv in fretes) or "Nenhum frete vinculado"
                st.caption(f"Saída {n:02d}: {resumo}")

    if cid and salvas and not provisoria:
        with SessionLocal() as db:
            resumo = resumo_saidas(consultar_saidas(db, cid))
        col_a, col_b = st.columns(2)
        col_a.metric("KM planejado da operação", f'{fmt.numero(resumo["km_planejado"], 2)} km')
        col_b.metric("KM real", f'{fmt.numero(resumo["km_real"], 0)} km' if resumo["km_real"] is not None else "Em andamento")
        for aviso in resumo["avisos"]:
            if "sobrepostos" in aviso or "inconsistentes" in aviso:
                st.warning(aviso)

    with st.expander("Adicionar ou atualizar uma saída", expanded=not saidas):
        choices = [("nova", None, "➕ Adicionar outra saída operacional")]
        for i, s in enumerate(saidas):
            codigo = str(s.get("id") or i)
            origem = f" · #{codigo}" if s["id"] in ids_salvos else " · provisória"
            choices.append((codigo, i, f'Saída {i + 1:02d}{origem} — {s.get("descricao") or "Sem descrição"}'))
        seletor = f"faeg_percurso_selec_{cid or 'rascunho'}"
        labels = {c[0]: c[2] for c in choices}
        atual_keys = [c[0] for c in choices]
        if st.session_state.get(seletor) not in atual_keys:
            st.session_state.pop(seletor, None)
        selected = st.selectbox("REGISTRO", atual_keys, format_func=lambda k: labels[k], key=seletor)
        entry = next((s for c, idx, _ in choices if c == selected and idx is not None for s in [saidas[idx]]), None)
        alvo = (ctx.viagem_sel_id, cid, selected)
        if st.session_state.get("_alvo_saida") != alvo:
            st.session_state["_alvo_saida"] = alvo
            st.session_state["_base_saida"] = entry.get("_versao") if entry else None
        if entry and entry["id"] in ids_salvos and not ctx.viagem_sel_id:
            st.caption("Para editar esta saída salva, abra um frete da operação.")
        if entry and entry.get("tem_trechos_legados"):
            st.warning("Esta saída possui trechos detalhados do formato anterior. Os trechos continuam válidos e não serão sobrescritos; a edição dos KM por componentes fica bloqueada até sua revisão.")
        revisao = st.session_state.get("_revisao_saida", 0)
        prefix = f"faeg_percurso_form_{cid or 'novo'}_{selected}_{revisao}"
        veic_ids = [v["id_veiculo"] for v in ctx.veiculos_db]
        if not veic_ids:
            st.warning("Primeiro cadastre um veículo na Etapa 11.")
            return
        if not entry and not get_campo("vei_id", 0):
            st.info("Selecione primeiro o veículo na Etapa 1. Depois cadastre a saída aqui.")
            return
        veic_default = entry.get("id_veiculo") if entry else get_campo("vei_id", 0)
        mot_default = entry.get("id_motorista") if entry else get_campo("mot_id", 0)
        if veic_default and veic_default not in veic_ids:
            st.warning(f"Veículo anterior #{veic_default} indisponível. Escolha a placa da saída.")
        mot_ids = [None] + [m["id_motorista"] for m in ctx.motoristas_db]
        if mot_default not in mot_ids:
            if mot_default:
                st.warning(f"Motorista anterior #{mot_default} indisponível. Confira a saída.")
            mot_default = None
        from faeg_app.observacoes import selecionado
        a,b = st.columns(2)
        vid = a.selectbox("VEÍCULO *", veic_ids, key=prefix + "_veiculo",
            index=veic_ids.index(veic_default) if veic_default in veic_ids else None,
            placeholder="Selecione a placa da saída",
            format_func=lambda v: next((f'{fmt.placa(x["placa"])} — {x["descricao_marca"]}' for x in ctx.veiculos_db if x["id_veiculo"] == v), str(v)))
        mid = b.selectbox("MOTORISTA", mot_ids, key=prefix + "_motorista", index=mot_ids.index(mot_default),
            format_func=lambda m: next((x["nome_completo"] for x in ctx.motoristas_db if x["id_motorista"] == m), "Não informado") if m else "Não informado")
        selecionado(ctx.veiculos_db, "id_veiculo", vid, "Veículo")
        selecionado(ctx.motoristas_db, "id_motorista", mid, "Motorista")
        with st.form(prefix, enter_to_submit=False):
            descricao = st.text_input("FINALIDADE DA SAÍDA *", value=entry["descricao"] if entry else "",
                                      placeholder="Ex.: Coletas preparatórias / Complementação / Entregas e retorno")
            d1,d2 = st.columns(2)
            data_inicio = d1.date_input("DATA DE SAÍDA DA BASE", value=entry["data_inicio"] if entry and entry.get("data_inicio") else get_campo("data_op", hoje_local()), format="DD/MM/YYYY")
            data_fim = d2.date_input("DATA DE CHEGADA À BASE", value=entry["data_fim"] if entry else None, format="DD/MM/YYYY")
            st.caption("Planejamento da saída: informe somente os trechos que realmente serão percorridos.")
            from faeg_app.simulador_ui import preparar_km, solicitar_km
            plano = preparar_km(ctx, prefix, vid, mid, data_inicio, not saidas and not entry)
            x,y,z = st.columns(3)
            bloqueado = bool(entry and entry.get("tem_trechos_legados"))
            def km(coluna, campo, rotulo, sufixo):
                chave = "w_" + prefix + sufixo
                if chave not in st.session_state:
                    st.session_state[chave] = _as_float(entry.get(campo)) if entry else 0.
                return coluna.number_input(rotulo, min_value=0., step=1., format="%.2f",
                                           disabled=bloqueado, key=chave)

            km_coletas = km(x, "km_saida_coletas", "KM saída / entre coletas", "_coletas")
            km_rota = km(y, "km_rota_principal", "KM rota principal", "_rota")
            km_retorno = km(z, "km_retorno_base", "KM retorno à base", "_retorno")
            planejado = round(km_coletas + km_rota + km_retorno, 2)
            if entry and not bloqueado and not planejado and not any(entry.get(k) for k in ("km_saida_coletas", "km_rota_principal", "km_retorno_base")):
                planejado = _as_float(entry.get("km_planejado_manual"))
            if bloqueado:
                planejado = _as_float(entry.get("km_planejado_manual"))
                st.caption("Os trechos detalhados desta saída histórica continuarão sendo a referência do fechamento.")
            else:
                st.caption(f"KM TOTAL PLANEJADO DESTA SAÍDA: **{fmt.numero(planejado, 2)} km**")
            o1,o2 = st.columns(2)
            odo_ini = o1.number_input("ODÔMETRO NA SAÍDA DA BASE", min_value=0, step=1,
                                      value=int(entry.get("odometro_inicial") or 0) if entry else 0)
            odo_fin = o2.number_input("ODÔMETRO NA CHEGADA À BASE", min_value=0, step=1,
                                      value=int(entry.get("odometro_final") or 0) if entry else 0)
            st.caption("Deixe a chegada e o odômetro final vazios/zero enquanto a saída estiver em andamento. O KM real é automático.")
            obs = st.text_area("OBSERVAÇÕES", value=entry.get("observacoes", "") if entry else "")
            if plano:
                st.caption("Plano da sessão · " + fmt.numero(plano["via"].km) +
                           " km. Preencha somente se os três campos de km estiverem zerados.")
                st.form_submit_button("Preencher km do plano", on_click=solicitar_km,
                                      args=(prefix, plano["chave"]))
            submit = st.form_submit_button("Salvar esta saída", type="primary", disabled=bool(entry and entry["id"] in ids_salvos and not ctx.viagem_sel_id))
        if submit:
            valores = {
                "id_veiculo": vid, "id_motorista": mid, "descricao": descricao.strip(),
                "data_inicio": data_inicio, "data_fim": data_fim,
                "odometro_inicial": odo_ini or None, "odometro_final": odo_fin or None,
                "km_saida_coletas": km_coletas, "km_rota_principal": km_rota,
                "km_retorno_base": km_retorno, "km_planejado_manual": planejado,
                "observacoes": obs,
            }
            try:
                validar_preenchimento_saida(valores)
                if ctx.viagem_sel_id and cid:
                    with escrita(SessionLocal, st.session_state) as db:
                        viagem = db.get(Viagem, ctx.viagem_sel_id, with_for_update=True)
                        if not viagem or viagem.id_ciclo != cid:
                            raise Conflito("O frete mudou de ciclo. Reabra a viagem.")
                        if entry:
                            atual = db.get(SaidaOperacional, entry["id"], with_for_update=True)
                            conferir(st.session_state["_base_saida"], versao(atual), "A saída")
                        salvar_saida(db, id_ciclo=cid, id_saida=entry["id"] if entry else None,
                                    **valores)
                        confirmar(db, st.session_state, operacao="saida", referencia=ctx.viagem_sel_id,
                                  _alvo_saida=None, _revisao_saida=revisao + 1)
                        from faeg_app.core import carregar_visao_operacional
                        carregar_visao_operacional.clear()
                else:
                    if entry:
                        provisoria[provisoria.index(entry)] = {**entry, **valores}
                    else:
                        provisoria.append({"id": str(uuid4()), **valores})
                    st.session_state["saidas_provisorias"] = provisoria
                    st.session_state["_revisao_saida"] = revisao + 1
                st.session_state.pop(seletor, None)
                st.toast("Saída registrada. Adicione outra se necessário.", icon="✅")
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
            except Exception:
                informar_falha("registrar a saída")
    st.markdown("**Saída de coleta deste frete**")
    st.caption("Vincule este frete a uma saída já cadastrada. A mesma saída pode receber vários fretes; seu KM não é repetido.")
    vinculos = {"": "Selecionar depois (sem vínculo de coleta)"}
    veiculos_por_saida = {}
    form = st.session_state["form_data"]
    for n, saida in enumerate(saidas, 1):
        chave = f"s:{saida['id']}" if saida["id"] in ids_salvos else f"p:{saida['id']}"
        veiculos_por_saida[chave] = saida["id_veiculo"]
        if saida["id_veiculo"] == form.get("vei_id"):
            vinculos[chave] = f"Saída {n:02d} — {saida.get('descricao') or 'Sem descrição'}"
    selecionada = saida_coleta.reconciliar(form, veiculos_por_saida, novo=not ctx.viagem_sel_id)
    if st.session_state.get("w_saida_coleta_ref") != selecionada:
        st.session_state["w_saida_coleta_ref"] = selecionada
    st.selectbox("SAÍDA VINCULADA À COLETA", list(vinculos), index=None,
                 format_func=vinculos.get, key="w_saida_coleta_ref", on_change=_escolher_saida)
    if form.get("_escolha_saida") == "revisar":
        st.warning("A saída anterior não está disponível para este frete. Confira o veículo e a saída.")
    if len(vinculos) - 1 < len(saidas):
        st.caption("O seletor mostra apenas saídas do veículo escolhido na etapa 1.")
    if form.get("_escolha_saida") == "automatica" and selecionada:
        st.caption("Saída vinculada automaticamente. Para adiar, escolha Selecionar depois.")
    if ctx.viagem_sel_id and not selecionada:
        st.caption("Este frete não possui saída de coleta vinculada. O vínculo pode ser registrado na edição.")
    if provisoria:
        st.info("As saídas estão no preenchimento atual. Use **Salvar rascunho** na barra lateral para guardá-las ou **Salvar viagem** quando completar os dados obrigatórios.")
