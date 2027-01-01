"""Consulta de fretes salvos e envio voluntário de um roteiro revisado."""
from html import escape

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from faeg_app import mapas, mapas_ui, roteiro
from faeg_app.ambientes import OFICIAL, sessao
from faeg_app.observacoes import aviso
from faeg_app.roteiro_ui import _contexto, _editar, _mapa


def abrir(ident):
    st.session_state["_rota_id"]=ident
    st.session_state["modo_roteiro"]=True
    st.session_state["menu_operacional_radio"]="10. Consultas Gerais"
    st.session_state.pop("roteiro_viagem",None)


def _lembrar():
    st.session_state["_rota_id"]=st.session_state["roteiro_viagem"]


def _lista(pontos):
    linhas=[]
    for i,(acao,rua) in enumerate(pontos,1):
        fim=i==len(pontos)
        cor="#bb4417" if fim else "#174b72"
        eixo="" if fim else '<span style="position:absolute;background:#c6d8e6;top:23px;bottom:0;width:2px;left:13px"></span>'
        linhas.append(f"""<div style="position:relative;padding:0 0 {4 if fim else 16}px 41px;line-height:1.5">{eixo}
        <span style="position:absolute;top:1px;left:0;background:{cor};color:white;font-weight:700;font-size:13px;
        border-radius:50%;width:28px;line-height:28px;text-align:center">{i}</span>
        <strong style="font-size:14px;color:#102f4a">{escape(acao)}</strong><br>
        <span style="font-size:13px;color:#435f76;overflow-wrap:anywhere">{escape(rua or "Complete o endereço")}</span></div>""")
    st.html('<div style="margin:6px 0">'+"".join(linhas)+'</div>')


@st.dialog("Mensagem para o motorista")
def _mensagem(texto):
    st.caption("Prévia do WhatsApp · confira a ordem e os endereços. Não há destinatário selecionado.")
    st.code(texto,language=None,wrap_lines=True)
    st.caption("Copie o roteiro acima ou abra o WhatsApp. Escolha a conversa e confirme o envio lá.")
    url = roteiro.whatsapp(texto)
    if not url:
        st.info("Roteiro longo. Copie o texto completo para preservar todos os trechos.")
    elif st.checkbox("Conferi as paradas e autorizo compartilhar o roteiro pelo WhatsApp.",
                     key=mapas_ui._id(texto) + "_autorizar"):
        st.link_button("Abrir WhatsApp", url, type="primary", width="stretch")
    if st.button("Voltar ao roteiro",width="stretch",key="rot_voltar"):
        st.rerun()


def consultar(viagens):
    try:
        _painel(viagens)
    except ValueError as exc:
        st.warning(str(exc))
    except (OSError,SQLAlchemyError):
        st.warning("Reabra a consulta para atualizar o roteiro.")


def _painel(viagens):
    elegiveis=[v for v in viagens if v["status"]!="Cancelada"]
    if not elegiveis:
        st.info("Nenhum frete salvo disponível.")
        return
    ids={v["id_viagem"]:v for v in elegiveis}
    def rotulo(k):
        v=ids[k]
        return f"{v['codigo_viagem']} · {v['cliente']} · {v['ciclo']}"
    atual=st.session_state.get("_rota_id")
    if st.session_state.get("roteiro_viagem") not in ids:
        st.session_state["roteiro_viagem"]=atual if atual in ids else next(iter(ids))
    a,b=st.columns([1.5,1],vertical_alignment="bottom")
    with a:
        ident=st.selectbox("Frete de referência",list(ids),index=None,format_func=rotulo,
            key="roteiro_viagem",on_change=_lembrar)
    if ident is None:
        st.caption("Escolha um frete de referência.")
        return
    with b:
        modo=st.segmented_control("Mostrar",["Só este frete","Ciclo completo"],
                 selection_mode="single",default="Ciclo completo" if ids[ident]["tipo_viagem"]=="Ciclo" else "Só este frete",
                 key=f"roteiro_escopo_{ident}",width="stretch")
    if modo is None:
        st.caption("Selecione o frete ou o ciclo para exibir as paradas.")
        return
    with sessao() as db:
        grupos=roteiro.carregar(db,ident,ciclo=modo=="Ciclo completo")
    base=mapas_ui._id(st.session_state.get("_periodo_faeg"), modo, ident, grupos)
    grupo=_contexto(grupos,base)
    if not grupo:return
    base+=mapas_ui._id(grupo)
    tarefas=list(grupo.tarefas)
    if any(t.feita for t in tarefas) and st.checkbox("Somente pendências",key=base+"_pend"):
        tarefas=[t for t in tarefas if not t.feita]
    if not tarefas:
        st.info("Este roteiro não tem tarefas pendentes.")
        return
    with st.expander("Ajustar roteiro",icon=":material/tune:"):
        tarefas=_editar(grupo,tarefas,base+mapas_ui._id(tarefas))
    if not tarefas:return
    pontos=roteiro.agrupar(tarefas)
    codigos=list(dict.fromkeys(t.codigo for t in tarefas if t.codigo))
    chave=base+mapas_ui._id(tarefas)
    esq,direita=st.columns([1.32,1],gap="medium")
    with esq:
        with st.container(border=True):
            st.markdown("**Mapa do percurso**")
            st.caption("Abra o Google Maps pelo link do roteiro ou confira aqui uma estimativa pelo Geoapify.")
            try:
                _mapa(pontos, chave)
            except (ValueError, mapas.Indisponivel) as erro:
                st.warning(str(erro))
    with direita:
        with st.container(border=True):
            st.html(f'<div style="font-size:12px;font-weight:700;color:#a13b16;letter-spacing:.04em">{escape(" · ".join(codigos))}</div><div style="font-size:18px;color:#14344e;font-weight:750;margin-top:4px">{len(pontos)} {"paradas" if len(pontos)>1 else "parada"}</div><div style="font-size:12px;color:#435f76;margin:4px 0 8px">{escape(grupo.titulo)}</div>')
            _lista(pontos)
            for rotulo, nota in dict.fromkeys(item for t in tarefas for item in t.avisos):
                aviso({"observacao_interna": nota}, rotulo or "Cadastro")
            if grupo.divergente:
                st.warning("Confira a frota desta saída antes de compartilhar.")
                return
            partes,texto=roteiro.preparar(pontos, teste=st.session_state.get("_periodo_faeg") != OFICIAL)
            if len(partes)>1:st.caption("Abra os trechos na ordem. A mensagem contém todos os links.")
            for n,parte in enumerate(partes,1):
                st.link_button("Abrir no Google Maps" if len(partes)==1 else f"Parte {n} · pontos {parte.inicio} a {parte.fim}",
                               parte.url,icon=":material/directions:",width="stretch",type="primary")
            if st.button("Prévia do WhatsApp",icon=":material/chat:",key=chave+"_msg",width="stretch"):
                _mensagem(texto)
            st.caption("O Google recebe os endereços ao abrir o link. Confira a sequência e os acessos. O caminho pode mudar.")
    st.caption("Esta consulta usa fretes salvos. Os ajustes ficam na tela e não alteram a viagem. As notas internas ficam fora da mensagem.")
