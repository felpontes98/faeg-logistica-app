"""Planejamento de referência da sessão. Sem escrita em qualquer tabela."""
from datetime import datetime, time
from hashlib import sha256

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from faeg_app.ambientes import sessao as SessionLocal
from faeg_app import agenda, peso, planejamento, simulador as sim
from faeg_app.formatacao import numero
from faeg_app.horario import agora_local, hoje_local
from faeg_app.recebimentos import centavos, moeda


def _contexto(ctx, form):
    if not form.get("vei_id"):
        raise ValueError("Selecione o veículo na etapa 1 para consultar a capacidade.")
    if peso.conferir(form).pendente:
        raise ValueError("Confira o peso da carga antes de simular.")
    with SessionLocal() as db:
        return planejamento.ler(db, form, ctx.viagem_sel_id, ctx.locais_db)


def _ler(ctx, form):
    if form.get("status_viagem") == "Cancelada":
        st.session_state.pop("_sim_plano", None)
        st.info("A simulação está indisponível para frete cancelado.")
        return
    try:
        dados = _contexto(ctx, form)
    except (SQLAlchemyError, OSError):
        st.warning("Não foi possível conferir a saída. Tente novamente antes de usar o plano.")
        return
    except ValueError as exc:
        st.warning(str(exc))
        st.session_state.pop("_sim_plano", None)
        return
    if st.session_state.get("_sim_plano", {}).get("revisao", dados["revisao"]) != dados["revisao"]:
        st.session_state.pop("_sim_plano", None)
        st.warning("A ficha ou a saída mudou. Recalcule o trajeto na etapa 2.")
    return dados


def _valor(col, texto, chave, padrao=0., *, fixo=False):
    escala = "%.4f" if texto.startswith("Diesel") else "%.3f" if texto.startswith("Consumo") else "%.2f"
    return col.number_input(texto, value=float(padrao) if padrao else None,
                            min_value=0., max_value=9999999999.99, step=0.1, format=escala,
                            key=chave, disabled=bool(fixo and padrao))


def _decimais(texto, chave, valor):
    return st.number_input(texto, min_value=0., max_value=9999999999.99, step=0.1,
                           value=float(valor), format="%.2f", key=chave)


def _montar_pedido(v, dados, p, prefixo, embarcado=False):
    chave = prefixo + v["codigo"]
    a, b = st.columns(2)
    kg = _valor(a, "Peso total (kg)", chave + "_kg", v.get("peso_kg"), fixo=True)
    volume = _valor(b, "Volume total (m³)", chave + "_volume", v.get("volume_m3"), fixo=True)
    paradas = []
    erros = []
    for coleta in ([False] if embarcado else [True, False]):
        rotulo = "Coleta" if coleta else "Entrega"
        local = dados["pontos"].get(v.get("col_id" if coleta else "ent_id"), {})
        if local:
            st.text(f"{rotulo} · #{local['id_local']} · {local['nome_local']} · "
                    f"{local['endereco_completo'] or 'Conferir acesso'} · "
                    f"{local['restricao_horario'] or 'Conferir horário'}")
        else:
            st.caption(f"{rotulo} sem local vinculado. Informe a referência apenas para simular.")
            if not st.text_input("Ponto de " + rotulo.lower(), key=chave + rotulo + "_ponto").strip():
                erros.append("Informe o ponto de " + rotulo.lower() + ".")
        dia = v.get("data_coleta" if coleta else "data_entrega") or p.partida.date()
        detalhe = v.copy()
        falta = not v.get("data_coleta" if coleta else "data_entrega")
        if falta:
            dia = st.date_input("Dia da " + rotulo.lower(), value=dia, format="DD/MM/YYYY",
                                key=chave + rotulo + "_dia")
            detalhe["data_coleta" if coleta else "data_entrega"] = dia
        minutos = st.number_input(f"{rotulo} · atendimento (min)", min_value=0, max_value=1440,
                                  value=None, key=chave + rotulo + "_min")
        try:
            agenda.interpretar(local.get("restricao_horario"))
        except ValueError:
            faixa = st.text_input("Atendimento confirmado, por exemplo 08h às 17h",
                                  key=chave + rotulo + "_expediente")
            if not faixa.strip():
                erros.append("Confirme com a portaria o intervalo de atendimento.")
            local = dict(local, restricao_horario=faixa)
        if not coleta and not v.get("janela_entrega_fim") and not v.get("janela_entrega_inicio"):
            ate = st.time_input("Prazo de entrega, se houver", value=None, step=60, key=chave + "_prazo")
            if ate is not None:
                detalhe.update(janela_entrega_inicio=time.min, janela_entrega_fim=ate)
        try:
            parada = planejamento.parada(detalhe, coleta, local, p.partida, minutos, kg, volume)
            st.caption(f"Atendimento em {dia:%d/%m} · {parada.inicio:%H:%M} a {parada.limite:%H:%M}")
            paradas.append(parada)
        except ValueError as exc:
            erros.append(str(exc))
    if not kg or not volume or any(s.minutos is None for s in paradas):
        erros.append("Complete peso, volume e duração de cada atendimento, inclusive quando durar zero minuto.")
    return paradas, erros


def _trechos(variantes, retorno, prefixo):
    caminhos = dict.fromkeys(par for ordem in variantes for par in sim.pares(ordem, retorno))
    st.markdown("**Trechos manuais**")
    st.caption("Informe o tempo de viagem com as pausas do trecho. A espera na portaria é calculada à parte. "
               "Distância zero só para o mesmo ponto. Inclua o pedágio só no sentido cobrado.")
    trechos = {}
    for n, (inicio, fim) in enumerate(caminhos, 1):
        st.text(f"{n}. {inicio} → {fim}")
        a, b, c = st.columns(3)
        chave = prefixo + inicio + "_" + fim
        km = _valor(a, "Distância (km)", chave + "_km")
        tempo = b.number_input("Viagem (min)", min_value=0, max_value=43200, value=None, key=chave + "_min")
        pedagio = c.number_input("Pedágio (R$)", min_value=0., max_value=999999., key=chave + "_ped")
        trechos[inicio, fim] = sim.Trecho(km, tempo, pedagio)
    return trechos


def _resumo(plano, preco):
    real, base = plano["via"], plano["base"]
    col1, col2, col3 = st.columns(3)
    col1.metric("Distância da rota", numero(real.km) + " km", delta=f"{numero(real.km - base.km)} km" if base.ordem else None,
                delta_color="off")
    col2.metric("Custo adicional" if base.ordem else "Custo estimado", moeda(plano["adicional"]))
    col3.metric("Contribuição estimada", moeda(centavos(preco) - plano["adicional"]) if preco else "Sem oferta")
    st.caption("Oferta menos custo adicional. Confira custos não informados antes de negociar.")


def _calcular(ctx, form, dados):
    prefixo = "sim_" + dados["revisao"][:12] + "_"
    if form.get("hora_real_col") or form.get("hora_real_ent") or form.get("status_viagem") in (
            "Cancelada", "Entregue", "Em Transporte", "Concluída"):
        st.info("A simulação insere uma coleta futura. Preserve o percurso realizado e use uma nova ficha para o encaixe.")
        return
    opcoes = ["Frete isolado", "Encaixe com carga a bordo"]
    if dados["outros"]:
        opcoes.append("Encaixe na saída vinculada")
        st.caption(f"Saída #{dados['saida']} · {len(dados['outros'])} outros pedidos pendentes. "
                   "Escolha o encaixe vinculado para considerar as respectivas paradas.")
    modo = st.radio("Cenário", opcoes, horizontal=True, key=prefixo + "modo")
    st.caption("A simulação usa as informações desta ficha e os trechos digitados. "
               "Confira os km na seção de mapas. Horários em Brasília. Apenas a referência confirmada fica nesta sessão.")
    if dados["historico"]:
        st.caption("A saída tem trechos históricos. A simulação mantém esses trechos intactos.")
    manual = modo == opcoes[1]
    outros = ([dict(codigo="A bordo", status_viagem="Em Transporte")] if manual
              else dados["outros"] if modo == "Encaixe na saída vinculada" else [])
    prefixo += str(opcoes.index(modo)) + "_"
    a, b = st.columns(2)
    dia = a.date_input("Dia da partida", value=dados["inicio"] or form.get("data_op") or hoje_local(),
                       format="DD/MM/YYYY", key=prefixo + "dia")
    hora = b.time_input("Hora de partida", value=time(8), step=60, key=prefixo + "hora")
    ponto = st.text_input("Base ou posição de partida", key=prefixo + "partida")
    retorno = st.checkbox("Incluir retorno à base", key=prefixo + "retorno")
    if retorno:
        base_txt = st.text_input("Base de retorno", key=prefixo + "base")
    else:
        base_txt = ""
    a, b = st.columns(2)
    kg = _valor(a, "Capacidade (kg)", prefixo + "kg", dados["capacidade"][0], fixo=True)
    vol = _valor(b, "Capacidade (m³)", prefixo + "m3", dados["capacidade"][1], fixo=True)
    a, b = st.columns(2)
    rendimento = _valor(a, "Consumo (km/l)", prefixo + "consumo", dados["consumo"][0])
    diesel = _valor(b, "Diesel (R$/l)", prefixo + "diesel", dados["consumo"][1])
    st.caption("Informe os custos conhecidos. Zero exclui o item do cálculo. Desgaste por km sem combustível.")
    a, b, c = st.columns(3)
    desgaste = a.number_input("Desgaste (R$/km)", min_value=0., max_value=9999., key=prefixo + "desgaste")
    tempo = b.number_input("Tempo (R$/h)", min_value=0., max_value=99999., key=prefixo + "hora_rs")
    extras = c.number_input("Extras do pedido (R$)", min_value=0., max_value=999999., key=prefixo + "extras")
    oferta = _decimais("Valor oferecido (R$)", prefixo + "oferta", form.get("valor_negociado") or 0)
    if dia is None or hora is None:
        st.info("Complete o dia e o horário de partida.")
        return
    p = sim.Parametros(datetime.combine(dia, hora), kg, vol, rendimento, diesel, desgaste, tempo, retorno, extras)
    fixas, embarcadas, erros = [], [], []
    for v in outros:
        embarcado = v.get("hora_real_col") is not None or v["status_viagem"] == "Em Transporte"
        st.markdown("**Carga já a bordo**" if embarcado else "**Pedido programado**")
        st.text(v["codigo"])
        pontos, avisos = _montar_pedido(v, dados, p, prefixo, embarcado)
        fixas.extend(pontos)
        if embarcado:
            embarcadas.extend(pontos)
        erros.extend(avisos)
    st.markdown("**Pedido em avaliação**")
    novo, avisos = _montar_pedido(dict(form, codigo="novo"), dados, p, prefixo)
    erros.extend(avisos)
    if not ponto.strip() or (retorno and not base_txt.strip()):
        erros.append("Confirme os pontos de partida e de retorno programado.")
    if not all((kg, vol, rendimento, diesel)):
        erros.append("Complete a capacidade do veículo, o consumo e o preço do diesel.")
    if erros:
        st.info(" ".join(dict.fromkeys(erros)))
        return
    travadas = 0
    if fixas:
        st.caption("Só as próximas paradas entram na comparação. A ordem dos pedidos existentes será preservada.")
        if len(fixas) > 1:
            mapa = {s.chave: s for s in fixas}
            sequencia = st.multiselect("Ordem atual · remova e selecione novamente na ordem do plano",
                                       list(mapa), default=list(mapa), key=prefixo + "ordem")
            if len(sequencia) != len(fixas):
                st.info("Inclua todas as paradas antes de continuar.")
                return
            fixas = [mapa[k] for k in sequencia]
        travadas = st.number_input("Primeiras paradas travadas", min_value=0, max_value=len(fixas),
                                   key=prefixo + "trava", help="O pedido só pode entrar depois desse bloco.")
    alternativas = list(sim.opcoes(fixas, novo, travadas))
    trechos = _trechos([fixas, *alternativas], retorno, prefixo)
    chave = sha256(repr((p, ponto, base_txt, fixas, novo, travadas, trechos, oferta)).encode()).hexdigest()[:16]
    if any(None in (t.km, t.minutos) for t in trechos.values()):
        st.caption("Trechos sem distância ou duração deixam a alternativa incompleta.")
    if not st.checkbox("Conferi os pontos, a ordem, a disponibilidade do motorista, as restrições e as cargas "
                       "que este veículo realmente transporta.", key=prefixo + "ok_" + chave):
        return
    try:
        base, aceitas, recusas = sim.comparar(fixas, novo, trechos, p, embarcadas, travadas)
    except (ValueError, OverflowError) as exc:
        st.warning(f"Confira o percurso atual antes do encaixe. {exc}")
        return
    if recusas:
        with st.expander("Alternativas incompletas ou incompatíveis", expanded=not aceitas):
            for ordem, erro in recusas:
                st.text(ordem + " · " + erro)
    if not aceitas:
        st.warning("Nenhuma alternativa validada. Confira os dados ou avalie outra saída.")
        return
    nomes = [" → ".join(v.ordem) + " · " + moeda(v.custo + centavos(extras)) for v in aceitas]
    escolha = st.selectbox("Ver alternativa · menor custo entre as válidas primeiro", list(range(len(nomes))),
                           format_func=nomes.__getitem__, key=prefixo + "op_" + chave)
    via = aceitas[escolha]
    adicional = via.custo - base.custo + centavos(extras)
    plano = dict(via=via, base=base, adicional=adicional, modo=modo, oferta=oferta, parametros=p,
                 partida=ponto, destino=base_txt, revisao=dados["revisao"], trechos=trechos,
                 instante=agora_local(), chave=chave, escolha=escolha)
    _resumo(plano, oferta)
    if base.ordem:
        st.caption(f"Sem o pedido · {numero(base.km)} km · {moeda(base.custo)} · fim {base.fim:%d/%m %H:%M}")
    st.caption(f"Com o pedido · {moeda(via.custo + centavos(extras))} · {numero(via.litros)} L · "
               f"pedágios {moeda(via.pedagios)} · {numero(via.vazio)} km vazio · "
               f"espera {via.espera} min · fim {via.fim:%d/%m %H:%M}")
    st.dataframe(list(via.detalhes), width="stretch", hide_index=True)
    st.caption("Peso (kg) e volume (m³) após cada parada. Espera em minutos. "
               "Usar no planejamento guarda uma referência temporária para as etapas 4 e 8. "
               "Os quilômetros oficiais continuam sob seu controle em Saídas operacionais.")
    if st.session_state.get("_sim_plano") and st.button("Manter plano anterior", key=prefixo + "manter"):
        st.info("Referência anterior preservada.")
    if st.button("Usar no planejamento", key=prefixo + "aceite_" + chave + str(escolha), type="primary"):
        st.session_state["_sim_plano"] = plano
        st.success("Referência confirmada na sessão. Nenhum lançamento foi criado.")
        st.rerun()


def solicitar_km(prefixo, chave):
    st.session_state["_sim_aplicar"] = (prefixo, chave)


def preparar_km(ctx, prefixo, veiculo, motorista, inicio, disponivel):
    """Antes dos campos do formulário, após o envio explícito dos valores visíveis."""
    estado = st.session_state
    pedido = estado.pop("_sim_aplicar", None)
    plano = estado.get("_sim_plano")
    if not plano or not disponivel or plano["modo"] != "Frete isolado":
        return None
    form = estado["form_data"]
    if not _ler(ctx, form) or "_sim_plano" not in estado:
        return None
    chaves = ["w_" + prefixo + k for k in ("_coletas", "_rota", "_retorno")]
    if pedido == (prefixo, plano["chave"]):
        if any(estado.get(k) for k in chaves):
            st.warning("Quilômetros já informados. As edições manuais foram mantidas.")
        elif (form.get("vei_id") != veiculo or (form.get("mot_id") or None) != (motorista or None)
              or inicio != plano["parametros"].partida.date()):
            st.warning("Confira veículo, motorista e dia da saída antes de usar o plano.")
        else:
            trechos = plano["via"].detalhes
            valores = [trechos[0]["Km"], trechos[1]["Km"], trechos[2]["Km"] if len(trechos) > 2 else 0.]
            for k, valor in zip(chaves, valores):
                estado[k] = float(valor)
            st.success("KM preenchidos. Confira antes de salvar a saída.")
    return plano


def painel(ctx, *, integrado=False):
    from contextlib import nullcontext
    with nullcontext() if integrado else st.expander("Simular rota · distância, prazo e custo", expanded=False):
        if not integrado and not st.toggle("Simular rota", key="w_ativar_simulador"):
            st.caption("Compare o frete isolado com um encaixe. Ative para informar tempos e distâncias.")
            return
        form = st.session_state["form_data"]
        dados = _ler(ctx, form)
        if dados:
            if st.session_state.get("_sim_plano"):
                st.caption("A referência anterior continua ativa até você confirmar a nova opção ou descartá-la.")
                if st.button("Descartar referência da sessão", key="w_sim_descartar"):
                    st.session_state.pop("_sim_plano", None)
            _calcular(ctx, form, dados)


def referencia(ctx, *, fechamento=False):
    estado = st.session_state
    form = estado["form_data"]
    if not estado.get("_sim_plano"):
        return
    dados = _ler(ctx, form)
    plano = estado.get("_sim_plano")
    if not dados or not plano:
        return
    with st.container(border=True):
        st.markdown("**Planejamento confirmado nesta sessão**")
        st.caption(f"{plano['modo']} · trechos manuais · {plano['instante']:%d/%m %H:%M} · Brasília")
        via = plano["via"]
        st.text(" → ".join([plano["partida"], *via.ordem] + ([plano["destino"]] if plano["destino"] else [])))
        preco = form.get("valor_negociado") or plano["oferta"]
        _resumo(plano, preco)
        st.caption("Referência comercial · " + ("negociado na ficha" if form.get("valor_negociado") else "oferta simulada")
                   + " · " + moeda(centavos(preco)) + ". A simulação fica fora da DRE.")
        if fechamento:
            mesma_saida = (dados["saida"] and plano["modo"] != "Encaixe com carga a bordo"
                            and not (plano["modo"] == "Frete isolado" and dados["outros"])
                            and not any(v.get("hora_real_col") or v["status_viagem"] == "Em Transporte"
                                        for v in dados["outros"]))
            if mesma_saida and dados["real"] is not None:
                st.caption(f"Saída #{dados['saida']} · {numero(dados['real'])} km reais · "
                           f"diferença de {numero(dados['real'] - via.km)} km em relação à referência.")
            else:
                st.caption("Sem comparação direta de km. Confira se o percurso corresponde à saída completa "
                           "e se os dois odômetros estão preenchidos.")
            st.caption("As despesas registradas aparecem no fechamento abaixo. O custo da rota é uma estimativa "
                       "da saída e não é rateado entre os fretes.")
        with st.expander("Conferir premissas e horários"):
            p = plano["parametros"]
            st.caption(f"{p.partida:%d/%m %H:%M} · {numero(p.rendimento, 3)} km/l · diesel R$ {numero(p.diesel, 4)}/l · "
                       f"desgaste R$ {numero(p.desgaste)}/km · R$ {numero(p.hora)}/h · "
                       f"extras {moeda(centavos(p.extras))} · pedágios {moeda(via.pedagios)}")
            st.dataframe(list(via.detalhes), width="stretch", hide_index=True)
