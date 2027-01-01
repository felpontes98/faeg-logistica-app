"""Etapa 4. Lançamento único e consulta do comprovante dos fretes vinculados."""
from faeg_app.horario import hoje_local
from hashlib import sha256

import streamlit as st
from faeg_app.ambientes import arquivo as nome_download

from database.models import RecebimentoConjunto, RecebimentoFrete
from faeg_app import comprovantes, gravacao as g
from faeg_app.core import exibir_indicadores, get_campo
from faeg_app.recebimento_conjunto import (
    FORMAS, cancelar_conjunto, conferir_valores, distribuir, opcoes, registrar_conjunto,
)
from faeg_app.recebimentos import assinatura, centavos, moeda


def _proximo():
    return st.session_state.get("_conjunto_n", 0) + 1


def _renovar():
    st.session_state["_conjunto_n"] = _proximo()
    st.session_state.pop("_conjunto_lista", None)
    st.session_state.pop("_conjunto_revisao", None)
    st.session_state.pop("_conjunto_ultimo", None)


def _tudo(chave, ids):
    st.session_state[chave] = ids


def _detalhe(abrir, numero, viagem=None, permitir_cancelar=False):
    with abrir() as db:
        recibos = db.query(RecebimentoFrete).filter_by(id_conjunto=numero).order_by(
            RecebimentoFrete.id_recebimento).all()
        if not recibos or (viagem and not any(r.id_viagem == viagem for r in recibos)):
            return
        grupo = db.get(RecebimentoConjunto, numero)
        if not grupo:
            return
        total = moeda(centavos(grupo.valor_total))
        ativos = [r for r in recibos if not r.cancelado]
        st.write(f"Recebimento #{numero} · {grupo.forma_pagamento} · {total} · "
                 f"{grupo.data_recebimento:%d/%m/%Y}" + ("" if ativos else " · Cancelado"))
        st.text(f"Referência  {grupo.referencia}")
        for r in recibos:
            saldo = centavos(r.valor_recebido)
            st.text(f"{r.viagem.codigo_viagem or r.id_viagem}  ·  {r.viagem.rota_destino or 'Destino não informado'}"
                    f"  ·  {moeda(saldo)}")
        if grupo.arquivo:
            ext = comprovantes.FORMATOS[grupo.tipo_arquivo]
            st.download_button("Baixar comprovante", data=grupo.arquivo, mime=grupo.tipo_arquivo,
                               file_name=nome_download(f"faeg-recebimento-{numero}.{ext}"), on_click="ignore",
                               key=f"rec_comprovante_{viagem}_{numero}", icon=":material/download:")
        else:
            st.caption("Sem anexo.")
        revisao = assinatura(ativos)
    if permitir_cancelar and ativos and viagem:
        if st.checkbox("Corrigir o recebimento inteiro", key=f"rec_corrigir_{numero}"):
            st.warning(f"O cancelamento reabre os saldos de todos os {len(ativos)} fretes acima. "
                       "O histórico e o comprovante permanecem disponíveis.")
            motivo = st.text_input("Motivo da correção", max_chars=200, key=f"rec_justificar_{numero}")
            if st.button("Cancelar o recebimento de " + total, key=f"rec_cancelar_grupo_{numero}",
                         disabled=len(motivo.strip()) < 6):
                with g.escrita(abrir, st.session_state) as db:
                    cancelar_conjunto(db, numero, viagem, revisao, motivo)
                    g.confirmar(db, st.session_state, operacao="cancelar_conjunto", referencia=numero,
                                _conjunto_n=_proximo())
                g.limpar_consultas()
                st.toast("Recebimento cancelado. Histórico preservado.")
                st.rerun()


def historico(abrir, viagem, recebimentos):
    grupos = sorted({r["id_conjunto"] for r in recebimentos if r.get("id_conjunto")}, reverse=True)
    if grupos:
        with st.expander("Pagamentos conjuntos e comprovantes"):
            numero = st.selectbox("Recebimento", grupos, format_func=lambda i: f"#{i}",
                                  key=f"rec_hist_conjunto_{viagem}")
            _detalhe(abrir, numero, viagem, permitir_cancelar=True)


def painel(abrir, prefixo, clientes=()):
    estado = st.session_state
    chave = f"{prefixo}grupo_{estado.get('_conjunto_n', 0)}_"
    sucesso = estado.get("_conjunto_ultimo")
    if sucesso and sucesso[0] == prefixo:
        st.success("Recebimento confirmado. Confira a distribuição abaixo.")
        with st.container(border=True):
            _detalhe(abrir, sucesso[1])
        st.button("Registrar outro pagamento", on_click=_renovar, key=chave+"novo", type="primary")
        return
    if estado.get("_conjunto_lista", (None,))[0] != chave:
        with abrir() as db:
            nomes, grupos = opcoes(db)
        estado["_conjunto_lista"] = chave, nomes, grupos
    _, nomes, grupos = estado["_conjunto_lista"]
    st.caption("Um pagamento para fretes do mesmo contratante. A lista considera os saldos já salvos.")
    if not nomes:
        st.info("Não há fretes com saldo em aberto.")
        st.button("Atualizar lista", key=chave+"atualizar", on_click=_renovar)
        return
    ids = list(nomes)
    atual = get_campo("cli_id")
    with st.container(border=True):
        st.markdown("**1 · Pagamento recebido**")
        cliente = st.selectbox("Contratante", ids, format_func=lambda i: f"{nomes[i]} · #{i}",
                               index=ids.index(atual) if atual in nomes else 0,
                               key=chave+"cliente", on_change=_trocar_cliente)
        from faeg_app.observacoes import selecionado
        selecionado(clientes, "id_cliente", cliente, "Contratante")
        k = chave + str(cliente) + "_" + str(estado.get("_conjunto_cliente", 0)) + "_"
        a, b, c = st.columns(3)
        total = centavos(a.number_input("Total recebido (R$)", min_value=0.01, max_value=9999999999.99,
                                        value=None, placeholder="0,00", format="%.2f", key=k+"total"))
        forma = b.selectbox("Forma de pagamento", FORMAS, key=k+"forma")
        dia = c.date_input("Data do recebimento", value=hoje_local(), format="DD/MM/YYYY", key=k+"data")
        a, b = st.columns(2)
        ref = a.text_input("Referência do pagamento", placeholder="ID da transação ou referência única",
                           max_chars=120, key=k+"referencia").strip()
        obs = b.text_input("Observação (opcional)", placeholder="Exemplo: fretes da semana",
                           max_chars=200, key=k+"obs")
        arquivo = st.file_uploader("Comprovante (opcional) · PDF, JPG ou PNG de até 5 MB",
                                   type=["pdf", "jpg", "jpeg", "png"], max_upload_size=5, key=k+"anexo")
    abertos = grupos[cliente]
    with st.container(border=True):
        st.markdown("**2 · Distribuição entre fretes**")
        st.caption("Selecione os fretes na ordem de pagamento. Ajuste as parcelas para deixar saldo em aberto.")
        ids = list(abertos)
        def rotulo(i):
            f = abertos[i]
            return f"{f.codigo} · {f.destino} · {moeda(f.saldo)}"
        a, b = st.columns(2)
        a.button(f"Selecionar todos ({len(ids)})", key=k+"todos", on_click=_tudo, args=(k+"ids", ids))
        b.button("Limpar seleção", key=k+"limpar", on_click=_tudo, args=(k+"ids", []))
        selecionados = st.multiselect("Fretes em aberto", ids, format_func=rotulo,
                                      placeholder="Escolha um ou mais fretes", key=k+"ids")
        itens = [abertos[i] for i in selecionados]
        padrao = distribuir(itens, total)
        valores = {}
        if itens and total:
            if st.button("Refazer distribuição automática", key=k+"refazer"):
                for i in selecionados:
                    estado.pop(k+f"parte_{i}", None)
            for f in itens:
                a, b = st.columns([2, 1], vertical_alignment="center")
                a.text(f"{f.codigo}  ·  {f.destino}")
                valores[f.id] = centavos(b.number_input(
                    f"Receber em {f.codigo} (R$)", min_value=0.0, max_value=f.saldo / 100,
                    step=1.0, format="%.2f", value=padrao[f.id] / 100, key=k+f"parte_{f.id}"))
                a.caption(f"Em aberto {moeda(f.saldo)}  ·  Após pagamento {moeda(f.saldo - valores[f.id])}")
        soma = sum(valores.values())
        diferenca = total - soma
        exibir_indicadores([("Total recebido", moeda(total)), ("Distribuído", moeda(soma)),
                            ("Falta distribuir" if diferenca >= 0 else "Acima do total",
                             moeda(abs(diferenca)), "destaque")])
    dados = arquivo.getvalue() if arquivo is not None else None
    revisao = (k, dia, forma, ref, obs, total, tuple(valores.items()),
               (arquivo.name, sha256(dados).digest()) if dados is not None else None)
    if estado.get("_conjunto_revisao") != revisao:
        estado.pop("_conjunto_revisao", None)
    if not total or not ref or not itens or not dia:
        st.caption("Informe valor, referência, data e fretes para revisar o pagamento.")
    elif diferenca or not all(valores.values()):
        st.warning("Distribua o valor exato. Retire da seleção os fretes que ficaram com zero.")
    elif "_conjunto_revisao" not in estado:
        if st.button("Revisar recebimento", type="primary", key=k+"revisar", width="stretch"):
            conferir_valores(cliente, itens, valores, total)
            if dados is not None:
                comprovantes.validar(arquivo.name, dados)
            estado["_conjunto_revisao"] = revisao
            st.rerun()
    else:
        quantidade = "1 frete" if len(itens) == 1 else f"{len(itens)} fretes"
        st.info(f"{nomes[cliente]} · {forma} de {moeda(total)} para {quantidade}. "
                + ("Um comprovante para todos." if dados is not None else "Sem anexo."))
        if st.button("Confirmar recebimento de " + moeda(total), type="primary", key=k+"confirmar",
                     width="stretch"):
            anexo = comprovantes.validar(arquivo.name, dados) if dados is not None else None
            try:
                with g.escrita(abrir, estado) as db:
                    numero = registrar_conjunto(db, cliente, itens, valores, total, dia, forma, ref, anexo, obs)
                    g.confirmar(db, estado, operacao="conjunto", referencia=numero,
                                _conjunto_n=_proximo(), _conjunto_ultimo=(prefixo, numero))
            except g.Conflito as erro:
                estado.pop("_conjunto_revisao", None)
                if estado.get(g.PENDENTE):
                    raise
                st.warning(str(erro))
            else:
                g.limpar_consultas()
                st.rerun()
    st.button("Descartar preenchimento e atualizar saldos", key=k+"atualizar", on_click=_renovar)


def _trocar_cliente():
    st.session_state["_conjunto_cliente"] = st.session_state.get("_conjunto_cliente", 0) + 1
    st.session_state.pop("_conjunto_revisao", None)
