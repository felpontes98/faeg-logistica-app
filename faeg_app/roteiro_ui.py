"""Roteiro do motorista. A leitura e os ajustes da tela não salvam a ficha."""
from dataclasses import replace
import streamlit as st

from faeg_app import mapas, mapas_ui, roteiro


def _contexto(grupos, base, ident):
    """Mostrar apenas a saída do frete de referência até uma escolha explícita."""
    if not grupos:
        return None
    if len(grupos) == 1:
        return grupos[0]
    inicial = next((i for i, g in enumerate(grupos)
                    if any(t.chave == f"c:{ident}" for t in g.tarefas)), None)
    opcoes = []
    for i, g in enumerate(grupos, 1):
        trechos = g.titulo.split(" · ")
        saida = trechos[0] if trechos[0].startswith("Saída ") else f"Grupo {i}"
        if len(trechos) >= 4:
            saida += f" · {trechos[1]}"
        codigos = [t.codigo for t in g.tarefas if t.chave.startswith("c:")]
        resumo = ", ".join(codigos) if len(codigos) < 4 else f"{len(codigos)} fretes"
        opcoes.append(f"{saida} · {resumo}")
    escolha = st.selectbox("Saída do ciclo", list(range(len(grupos))), index=inicial,
                           format_func=opcoes.__getitem__, key=base + "_grupo",
                           placeholder="Selecione a saída",
                           help="Cada roteiro reúne uma saída, um motorista e um veículo.")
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
