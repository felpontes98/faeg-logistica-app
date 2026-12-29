"""Edição e revisão de rotas. Os eventos são conferidos antes do cabeçalho."""
import streamlit as st
from faeg_app import formatacao as fmt

from faeg_app import rotas


def capturar_edicoes(estado, alterado=None):
    """Ignorar widgets de uma revisão anterior e capturar a última edição antes de salvar."""
    form = estado["form_data"]
    for campo, revisao in estado.get("_editores_rota", {}).items():
        chave = f"w_{campo}"
        if chave not in estado or revisao != rotas.estado(form, campo).get("revisao"):
            continue
        if campo == alterado or estado[chave] != form[campo]:
            rotas.editar(form, campo, estado[chave])


def _editar(campo):
    capturar_edicoes(st.session_state, campo)


def _solicitar(campo, revisao, acao):
    st.session_state["_pedido_rota"] = (campo, revisao, acao)
    st.session_state["_reler_cadastros"] = True


def aplicar_decisao(estado):
    form = estado["form_data"]
    pedido = estado.pop("_pedido_rota", None)
    if pedido:
        campo, revisao, acao = pedido
        if acao == "historico":
            valido = (revisao == rotas.revisoes(form) and form.get("_rota_legada")
                      and rotas.pendencias(form) == ["Histórico"])
            if valido:
                form.pop("_rota_legada")
        else:
            valido = rotas.decidir(form, campo, revisao, acao)
        if not valido:
            st.warning("A rota mudou. Confira a comparação atual antes de escolher.")
    for campo in rotas.VINCULO:
        chave = f"w_{campo}"
        if chave in estado and estado[chave] != form[campo]:
            estado[chave] = form[campo]


def campo_rota(campo, exemplo):
    estado = st.session_state
    form = estado["form_data"]
    estado.setdefault("_editores_rota", {})[campo] = rotas.estado(form, campo)["revisao"]
    chave = f"w_{campo}"
    estado.setdefault(chave, form[campo])
    st.text_input(f"{rotas.ROTULO[campo].upper()} (CIDADE / UF)", placeholder=exemplo,
                  key=chave, on_change=_editar, args=(campo,))


def previa_local(prefixo, ident, local):
    """Usar sempre a mesma versão do endereço que gerou a sugestão."""
    campos = (("CEP", "cep", "cep"), ("ENDEREÇO COMPLETO", "endereco_completo", "end"),
              ("CIDADE", "cidade", "cid"), ("UF", "uf", "uf"))
    for coluna, (titulo, atributo, sufixo) in zip(st.columns([0.9, 2.3, 1.3, 0.55]), campos):
        chave = f"p_{prefixo}_{sufixo}_{ident}"
        valor = (local or {}).get(atributo) or ""
        if atributo == "cep":
            valor = fmt.cep(valor)
        elif atributo == "uf":
            valor = valor.upper()
        st.session_state[chave] = valor
        coluna.text_input(titulo, disabled=True, key=chave)


def painel_rota(campo):
    form = st.session_state["form_data"]
    e = rotas.estado(form, campo)
    rotulo = rotas.ROTULO[campo]
    rev = e["revisao"]

    def botao(coluna, texto, acao, ajuda=None):
        coluna.button(texto, key=f"{campo}_{acao}_{rev}", on_click=_solicitar,
                      args=(campo, rev, acao), help=ajuda)

    if not e["id"] and not e["texto"] and e["modo"] == "livre":
        return
    if e["pendencia"]:
        st.warning(f"{rotulo} · {e['pendencia']}")
    if not e["sugestao"]:
        if e["texto"]:
            st.text(f"{rotulo} · {e['texto']} (manual)")
        return
    if e["modo"] == "automatico":
        with st.container(horizontal=True, vertical_alignment="center", key=f"resumo_rota_{campo}"):
            st.text(f"{rotulo} · {e['texto']} (automático)", width="content")
            botao(st, f"Manter {rotulo.lower()} como manual", "proteger",
                  "Preserva o texto mesmo se você trocar o local.")
        return
    atual, sugerida = st.columns(2)
    atual.caption(f"{rotulo} · minha rota")
    atual.text(e["texto"] or "Campo vazio")
    sugerida.caption(f"Cidade do local #{e['id']}")
    sugerida.text(e["sugestao"])
    if e["pendencia"] and e["texto"].strip():
        botao(atual, "Manter minha rota", "manter")
    elif not e["pendencia"]:
        atual.caption("Edição manual preservada")
    botao(sugerida, "Usar cidade do local", "usar")


def revisar_historico():
    form = st.session_state["form_data"]
    if form.get("_rota_legada"):
        st.warning("O histórico não identifica as duas cidades com segurança. Confira a nova rota.")
        st.text(form["_rota_legada"])
        st.button("Confirmar substituição do resumo antigo", on_click=_solicitar,
                  args=(None, rotas.revisoes(form), "historico"),
                  disabled=rotas.pendencias(form) != ["Histórico"])
