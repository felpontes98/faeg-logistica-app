"""Roteiro do motorista. A leitura e os ajustes da tela não salvam a ficha."""
from dataclasses import replace
import streamlit as st

from faeg_app import mapas, mapas_ui, roteiro


def _contexto(grupos, base):
    if len(grupos) == 1:
        return grupos[0]
    st.info("Este ciclo tem roteiros separados por saída, motorista, veículo ou data. "
            "Escolha um grupo de cada vez para não misturar os destinos.")
    opcoes = []
    for n, g in enumerate(grupos, 1):
        fretes = ", ".join(t.codigo for t in g.tarefas if t.chave.startswith("c:"))
        opcoes.append(f"{n}. {g.titulo} · {fretes}")
        st.text(opcoes[-1])
        st.text(" → ".join(t.endereco or "Revisar endereço" for t in g.tarefas))
    escolha = st.selectbox("Roteiro para o motorista", range(len(grupos)), index=None,
                           format_func=opcoes.__getitem__, placeholder="Selecione a saída e os fretes",
                           key=base + "_grupo")
    return grupos[escolha] if escolha is not None else None


def _editar(grupo, tarefas, base):
    itens = {t.chave: t for t in tarefas}
    if grupo.trechos:
        st.caption("Existem trechos manuais da saída. Confira bases, passagens e retornos "
                   "que faltam na lista antes de confirmar.")
        enderecos = list(dict.fromkeys(t.strip() for par in grupo.trechos for t in par if t.strip()))
        extras = st.multiselect("Incluir pontos dos trechos manuais", enderecos, key=base + "_extras")
        for i, rua in enumerate(extras):
            itens[f"x:{i}"] = roteiro.Tarefa(f"x:{i}", "Passagem", rua)
    if st.checkbox("Ajustar ordem, endereços, partida ou retorno", key=base + "_editar"):
        st.caption("Ajustes só para este roteiro. Retire e inclua de novo para mudar a ordem. "
                   "Mantenha cada coleta antes da respectiva entrega.")
        def rotulo(c):
            t = itens[c]
            ref = " · " + t.codigo if t.codigo else ""
            return t.tipo + ref + " · " + t.endereco
        base += mapas_ui._id(itens)
        ordem = st.multiselect("Ordem das tarefas", list(itens), default=list(itens),
                               format_func=rotulo, key=base + "_ordem")
        tarefas = mapas.ordenar(itens, ordem)
        saida = st.text_input("Partida opcional", placeholder="Ex. endereço da base",
                              key=base + "_partida", max_chars=240).strip()
        if saida:
            tarefas.insert(0, roteiro.Tarefa("base", "Partida", saida))
        tarefas = [replace(t, endereco=st.text_input(
            f"{i}. {t.tipo} {t.codigo}",
            value=t.endereco, max_chars=240, key=base + "_" + t.chave).strip())
            if t.chave != "base" else t for i, t in enumerate(tarefas, 1)]
        if tarefas and st.checkbox("Retornar ao primeiro ponto", key=base + "_volta"):
            tarefas.append(roteiro.Tarefa("fim", "Retorno", tarefas[0].endereco))
        return tarefas
    if len(itens) > len(tarefas):
        st.info("Ative o ajuste de ordem para posicionar os pontos dos trechos.")
        return []
    return tarefas


def _mapa(pontos, marca):
    if len(pontos) < 2:
        return
    if len(pontos) > mapas.LIMITE:
        st.caption(f"Mapa interno limitado a {mapas.LIMITE} pontos. Use os links do Google Maps do roteiro.")
        return
    if not st.toggle("Conferir o traçado dentro da FAEG", key=marca + "_mapa"):
        return
    from streamlit.errors import StreamlitSecretNotFoundError
    try:
        chave = st.secrets.get("mapas", {}).get("geoapify", "")
    except StreamlitSecretNotFoundError:
        chave = ""
    if not chave:
        st.info("Mapa interno indisponível. Você pode abrir os pontos no Google Maps.")
        return
    nomes, ruas = zip(*pontos)
    mapas_ui.mostrar_mapa(chave, marca, list(range(len(ruas))), list(ruas), nomes)


def painel(ctx):
    with st.expander("Roteiro e custos", icon=":material/route:"):
        if not st.toggle("Habilitar roteiro", key="rot_ficha"):
            st.caption("Planeje o percurso e confira os custos da ficha.")
            return
        aba = st.radio("Planejamento", ["Mapa da ficha", "Custos e prazos"],
                       horizontal=True, key="rot_opcao")
        if aba == "Mapa da ficha":
            mapas_ui.painel(ctx, integrado=True)
        else:
            from faeg_app import simulador_ui
            simulador_ui.painel(ctx, integrado=True)
