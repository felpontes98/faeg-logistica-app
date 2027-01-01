"""Mapa da ficha e das consultas. A operação só envia endereços após revisão."""
from hashlib import sha256
import streamlit as st
from sqlalchemy.exc import SQLAlchemyError
from faeg_app.ambientes import sessao as SessionLocal
from database.models import Viagem
from faeg_app import mapas, planejamento
from faeg_app.core import situacao_operacional
from faeg_app.formatacao import numero


def _id(*itens):
    return sha256(repr(itens).encode()).hexdigest()[:14]


def _dados(ctx, ident):
    with SessionLocal() as db:
        if ident is not None:
            v = db.get(Viagem, ident)
            if not v:
                raise ValueError("Frete indisponível. Atualize a consulta.")
            form = dict(planejamento.dados_frete(v), vei_id=v.id_veiculo,
                        rota_origem=v.rota_origem, rota_destino=v.rota_destino,
                        saida_coleta_ref=f"s:{v.id_saida_coleta}" if v.id_saida_coleta else "")
        else:
            form = st.session_state["form_data"].copy()
            ident = ctx.viagem_sel_id
            form["codigo"] = "Ficha atual"
        if form.get("status_viagem") == "Cancelada":
            raise ValueError("Escolha um frete que não esteja cancelado.")
        if not form.get("vei_id"):
            raise ValueError("Escolha o veículo na etapa 1.")
        dados = planejamento.ler(db, form, ident, ctx.locais_db)
    return form, dados


def _paradas(form, dados, vinculada):
    selecionados = dados["outros"] + [form] if vinculada else [form]
    itens = {}
    for idx, pedido in enumerate(selecionados):
        estado = situacao_operacional(pedido.get("status_viagem"))
        if vinculada and (pedido.get("hora_real_ent") or estado in ("Entregue", "Concluída", "Cancelada")):
            continue
        ja_coletado = vinculada and (pedido.get("hora_real_col") or estado == "Em Transporte")
        for codigo, texto, campo, resumo in (("c", "Coleta", "col_id", "rota_origem"),
                                              ("e", "Entrega", "ent_id", "rota_destino")):
            if codigo == "c" and ja_coletado:
                continue
            local = dados["pontos"].get(pedido.get(campo))
            nome = f"{texto} · {pedido['codigo']}"
            if local:
                nome += f" · local {local['id_local']}"
            itens[f"{codigo}:{idx}"] = (nome, mapas.endereco(local, pedido.get(resumo)))
    return itens


def _tempo(minutos):
    h, m = divmod(minutos, 60)
    return f"{h} h {m:02d} min" if h else f"{m} min"


def _resultado(chave, dados, pontos, nomes, prefixo):
    vias = dados["vias"]
    for aviso in dados["avisos"]:
        st.warning(aviso)
    if not vias:
        return
    opcoes = {v.criterio: v for v in vias}
    if len(vias) < 3 and not dados["avisos"]:
        st.caption("Critérios com o mesmo caminho aparecem uma vez.")
    st.markdown("**Compare os caminhos**")
    ordem = sorted(vias, key=lambda x: (x.minutos, x.km))
    for i, v in enumerate(ordem):
        nome = mapas.CRITERIOS[v.criterio]
        destaque = " · menor tempo estimado" if i == 0 and len(vias) > 1 and v.minutos < ordem[1].minutos else ""
        st.markdown(f"**{nome}** · {numero(v.km)} km · {_tempo(v.minutos)}{destaque}")
    opcao = st.radio("Trajeto no mapa", [v.criterio for v in ordem], format_func=mapas.CRITERIOS.get,
                     horizontal=True, key=prefixo + "_rota")
    via = opcoes[opcao]
    if opcao in dados["imagens"]:
        st.image(dados["imagens"][opcao], width="stretch")
    elif st.button("Carregar mapa deste caminho", key=prefixo + "_carregar"):
        try:
            dados["imagens"][opcao] = mapas.imagem(chave, via, pontos)
            st.rerun()
        except mapas.Indisponivel as exc:
            st.warning(str(exc))
    st.caption("[© Geoapify](https://www.geoapify.com/) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)")
    st.markdown("**Paradas e distância por trecho**")
    for i, (nome, ponto) in enumerate(zip(nomes, pontos)):
        st.text(f"{i+1}. {nome} · {ponto.texto}")
        if i < len(via.trechos):
            km, tempo = via.trechos[i]
            st.caption(f"↳ Até a próxima parada · {numero(km)} km · {_tempo(tempo)}")
    st.caption("Tempo de direção aproximado. Não inclui carga, espera, descanso nem atendimento. "
               "Confira restrições, acessos, pedágios, capacidade e horários antes de aceitar um frete. "
               "Nenhum km ou valor é gravado pelo mapa.")


def _consulta(chave, form, dados, origem):
    rev = _id(origem, dados["revisao"], st.session_state.get("_conta_faeg"))
    base = "geo_" + rev
    vinculada = False
    if dados["outros"]:
        vinculada = st.radio("Traçar percurso", ["Só este frete", "Paradas pendentes da saída"],
                             horizontal=True, key=base + "_modo") != "Só este frete"
    if vinculada:
        st.caption(f"Saída {dados['saida']} do ciclo · apenas os fretes desta saída. "
                   "Coletas realizadas e entregas encerradas ficam fora. Revise a sequência.")
    else:
        st.caption("Usa os endereços atuais dos locais vinculados. O traçado é uma estimativa, inclusive em fretes antigos.")
    itens = _paradas(form, dados, vinculada)
    prefixo = base + _id(itens)
    if not itens:
        st.info("Não há paradas pendentes para esta saída.")
        return
    if vinculada:
        ordem = st.multiselect("Ordem das paradas · remova e selecione na ordem desejada",
                               list(itens), default=list(itens), format_func=lambda x: itens[x][0],
                               key=prefixo + "_ordem")
    else:
        ordem = list(itens)
    pares = mapas.ordenar(itens, ordem)
    incluir = st.checkbox("Sair de outra base ou posição", value=vinculada, key=prefixo + "_base")
    if incluir:
        pares.insert(0, ("Partida", ""))
    voltar = st.checkbox("Voltar ao primeiro ponto", key=prefixo + "_volta")
    if len(pares) + int(voltar) > mapas.LIMITE:
        st.info(f"Esta saída excede {mapas.LIMITE} pontos. Consulte por frete.")
        return
    st.caption("Revise os endereços abaixo. Alterações valem só para o mapa. "
               "Retire nomes de pessoas, documentos, contatos e instruções de portaria.")
    nomes, textos = [], []
    codigos = (["base"] if incluir else []) + ordem
    for i, (nome, texto) in enumerate(pares, 1):
        nomes.append(nome)
        textos.append(st.text_input(f"{i}. {nome}", value=texto, key=prefixo + "_end_" + codigos[i-1],
                                    max_chars=240, placeholder="Rua, número, cidade, UF ou CEP").strip())
    if voltar:
        nomes.append("Retorno")
        textos.append(textos[0])
    if len(set(textos)) < 2:
        st.info("Informe ao menos dois endereços diferentes. Você também pode vincular os locais nas etapas 5 e 6.")
        return
    mostrar_mapa(chave, prefixo, ordem, textos, nomes, voltar)


def mostrar_mapa(chave, prefixo, ordem, textos, nomes, voltar=False):
    consulta = _id(prefixo, ordem, textos, voltar)
    guardado = st.session_state.get("_mapas_consulta", {})
    if guardado.get("chave") != consulta:
        guardado = {}
    st.caption("Ao localizar, o Geoapify recebe apenas os endereços revisados. "
               "Ao traçar, recebe as coordenadas e o perfil de veículo. A consulta consome a cota diária.")
    if st.button("Localizar paradas", key=prefixo + "_buscar", icon=":material/location_on:"):
        mapas.revisar(textos)
        st.session_state.pop("_mapas_consulta", None)
        with st.spinner("Localizando os pontos…"):
            locais = {t: mapas.localizar(chave, t) for t in dict.fromkeys(textos)}
        guardado = dict(chave=consulta, locais=locais, rodada=st.session_state.get("_mapas_rodada", 0)+1)
        st.session_state["_mapas_rodada"] = guardado["rodada"]
        st.session_state["_mapas_consulta"] = guardado
    if not guardado:
        return
    st.caption("[© Geoapify](https://www.geoapify.com/) · [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)")
    pontos = []
    prefixo = consulta + "_" + str(guardado["rodada"])
    for i, t in enumerate(textos):
        if voltar and i == len(textos)-1:
            pontos.append(pontos[0])
            break
        encontrados = guardado["locais"][t]
        if not encontrados:
            st.warning(f"Ponto {i+1} não encontrado. Revise o endereço e localize novamente.")
            return
        idx = st.selectbox(f"Confirmar ponto {i+1} · {nomes[i]}", range(len(encontrados)),
                           format_func=lambda j, lista=encontrados: lista[j].texto,
                           index=0 if len(encontrados)==1 else None, placeholder="Escolha o endereço",
                           key=f"{prefixo}_{i}")
        ponto = encontrados[idx] if idx is not None else None
        if ponto and ponto.tipo not in ("building", "amenity"):
            st.warning(f"Ponto {i+1} aproximado. Confirme o número e o acesso antes de seguir.")
        pontos.append(ponto)
    perfil = st.selectbox("Perfil rodoviário", list(mapas.PERFIS), index=None,
                          format_func=mapas.PERFIS.get, placeholder="Escolha o perfil do veículo", key=prefixo + "_perfil")
    if None in pontos or perfil is None:
        st.caption("Escolha os endereços encontrados e o perfil de veículo.")
        return
    marca = _id(prefixo, pontos, perfil)
    if not st.checkbox("Conferi os pontos, a ordem e o perfil. Quero consultar estes trajetos no Geoapify.",
                       key=marca + "_confirmo"):
        return
    if st.button("Traçar e comparar", key=marca + "_mapa", icon=":material/route:", type="primary"):
        guardado.pop("resultado", None)
        with st.spinner("Comparando trajetos rodoviários…"):
            vias, avisos = mapas.alternativas(chave, pontos, perfil)
            resultado = dict(marca=marca, vias=vias, avisos=avisos, imagens={})
            guardado["resultado"] = resultado
            for via in sorted(vias, key=lambda v: (v.minutos, v.km)):
                try:
                    resultado["imagens"][via.criterio] = mapas.imagem(chave, via, pontos)
                except mapas.Indisponivel:
                    st.warning("Não foi possível exibir um dos mapas. Os dados dos trechos estão disponíveis.")
                    break
    resultado = guardado.get("resultado", {})
    if resultado.get("marca") == marca:
        _resultado(chave, resultado, pontos, nomes, marca)


def painel(ctx, ident=None, *, integrado=False):
    from contextlib import nullcontext
    origem = "consulta" if ident is not None else "ficha"
    with nullcontext() if integrado else st.expander("Mapa e alternativas de trajeto", icon=":material/map:"):
        if not integrado and not st.toggle("Planejar no mapa", key=f"geo_ativar_{origem}"):
            st.caption("Confira caminhos, distâncias e tempo de direção a partir dos locais do frete.")
            return
        from streamlit.errors import StreamlitSecretNotFoundError
        try:
            chave = st.secrets.get("mapas", {}).get("geoapify", "")
            if not chave:
                st.info("Mapas sem configuração neste ambiente. O simulador manual continua disponível na etapa 2.")
                return
            form, dados = _dados(ctx, ident)
            _consulta(chave, form, dados, origem)
        except StreamlitSecretNotFoundError:
            st.info("Mapas sem configuração neste ambiente. O simulador manual continua disponível na etapa 2.")
        except (ValueError, mapas.Indisponivel) as exc:
            st.warning(str(exc))
        except (SQLAlchemyError, OSError):
            st.warning("Não foi possível conferir o cadastro. Tente de novo antes de traçar o caminho.")
