"""Controles para proteção da ficha. Os callbacks só enfileiram intenções."""
from datetime import timezone

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

from database.connection import SessionLocal
from faeg_app import recuperacao as copias
from faeg_app.core import ha_edicao, limpar_widgets_viagem, memorizar_ficha
from faeg_app.gravacao import Conflito, PENDENTE
from faeg_app.vinculos import CAMPOS, renovar_contexto
from faeg_app.virada import BRASILIA

ROTULOS = {
    **CAMPOS, "id_viagem_label": "Código", "id_frete": "Frete", "data_op": "Data da operação",
    "tipo_material": "Material", "saidas": "Saídas provisórias", "despesas": "Despesas temporárias",
    "qt_volumes": "Volumes", "valor_adiant": "Adiantamento", "perc_adiant": "% de adiantamento",
    "nfe": "NF-e", "mdfe": "MDF-e", "cte": "CT-e", "odo_ini": "Odômetro inicial",
    "odo_fin": "Odômetro final", "rota_origem": "Origem", "rota_destino": "Destino",
    "data_adiant": "Data de adiantamento", "cli_id": "Contratante",
    "execucao_coleta": "Execução da coleta",
}


def _brasilia(ref):
    return ref["atualizado"].replace(tzinfo=timezone.utc).astimezone(BRASILIA)


def preferencias():
    if not copias.disponivel(st.session_state):
        st.caption("Recuperação automática pausada até a liberação da produção.")
        return
    st.toggle("Recuperação automática", value=True, key="_auto_ativo",
              help="Nesta sessão, protege a ficha de frete por 7 dias após a última alteração. "
                   "Inclui saídas e despesas provisórias já adicionadas. Não inclui anexos, cadastros "
                   "ou pagamentos. Desligar pausa novas cópias e mantém as anteriores.")


def _pedir(acao, codigo, revisao, destino=None):
    st.session_state["_pedido_copia"] = (acao, codigo, revisao, destino)


def processar_pedido():
    # Executado somente após autenticação, controle da virada e verificação de transações.
    estado = st.session_state
    excluir = estado.pop("_excluir_ao_trocar", None)
    pedido = estado.pop("_pedido_copia", None)
    try:
        if excluir:
            copias.descartar(SessionLocal, estado, excluir["codigo"], excluir["revisao"])
        if not pedido:
            return
        acao, codigo, revisao, destino = pedido
        if acao == "excluir":
            copias.descartar(SessionLocal, estado, codigo, revisao)
            st.toast("Cópia descartada.")
        elif acao == "retomar":
            dados = copias.retomar(SessionLocal, estado, codigo, revisao)
            limpar_widgets_viagem()
            for chave in ("edicao_despesa", "_pedido_coleta", "_pedido_execucao", "_troca_pendente"):
                estado.pop(chave, None)
            renovar_contexto(dados["form_data"])
            estado.update(dados)
            memorizar_ficha(estado)
            estado["_reler_cadastros"] = True
            estado["menu_operacional_radio"] = destino
            st.success("Preenchimento recuperado. Revise a ficha antes de salvar a viagem.")
    except Conflito as erro:
        st.warning(str(erro))
    except (SQLAlchemyError, OSError, ValueError, TypeError, KeyError):
        st.warning("Não foi possível concluir a ação. Confira suas cópias antes de tentar de novo.")


def proteger_ficha(numero=None):
    estado = st.session_state
    if not copias.disponivel(estado):
        return
    if numero and numero <= 8:
        estado["_etapa_ficha"] = numero
    if not estado.get("_auto_ativo", True):
        st.sidebar.caption("Cópias pausadas nesta sessão. Alterações novas não estão protegidas.")
        return
    if estado.get(PENDENTE) or estado.get("_conflito_frete"):
        st.sidebar.caption("Recuperação em pausa. Confira a gravação da ficha.")
        return
    try:
        copias.guardar(SessionLocal, estado, estado.get("_etapa_ficha", 1))
    except Conflito as erro:
        st.sidebar.warning(str(erro))
        return
    except (SQLAlchemyError, OSError, ValueError, TypeError, KeyError, RuntimeError):
        st.sidebar.warning("Cópia automática sem confirmação. Mantenha a aba aberta e tente atualizar.")
        return
    ref = estado.get("_copia")
    if ref:
        st.sidebar.caption(f"Cópia pessoal · {_brasilia(ref):%d/%m às %H:%M} · viagem ainda não salva")


def exibir_copias(menu):
    estado = st.session_state
    try:
        opcoes = {r["codigo"]: r for r in copias.listar(SessionLocal, estado)}
    except (SQLAlchemyError, OSError, ValueError, TypeError, KeyError):
        st.warning("Não foi possível consultar seus preenchimentos. Atualize antes de iniciar outra ficha.")
        return
    if not opcoes:
        return
    st.markdown("#### Retomar preenchimento")
    st.caption("Só você vê estas cópias. Disponíveis por 7 dias após a última alteração. "
               "Retomar transfere a edição para esta aba e não grava um frete.")
    def titulo(k):
        r = opcoes[k]
        if r.get("incompativel"):
            return f"Cópia indisponível · {_brasilia(r):%d/%m às %H:%M:%S} · {k[:6]}"
        alvo = f"Viagem #{r['viagem']}" if r["viagem"] else (
            f"Rascunho #{r['rascunho']}" if r["rascunho"] else "Nova viagem")
        return f"{alvo} · etapa {r['etapa']} · {_brasilia(r):%d/%m às %H:%M:%S} · {k[:6]}"

    chave = st.selectbox("Minhas cópias", list(opcoes), format_func=titulo, key="minha_copia")
    item = opcoes[chave]
    identificador = f"{chave}_{item['revisao']}"
    if item.get("incompativel"):
        st.warning("Não foi possível ler esta cópia. Você pode conferir as demais sem descartá-la.")
    else:
        campos = [ROTULOS.get(k, k.replace("_", " ").capitalize()) for k in item["alterados"]]
        st.text("Alterações · " + ", ".join(campos))
        if item.get("previa"):
            st.text(item["previa"])
        bloqueado = ha_edicao(estado) or bool(estado.get("_copia"))
        if bloqueado:
            st.caption("Guarde ou conclua sua ficha atual antes de retomar outra.")
        st.button("Retomar e revisar", key="retomar_" + identificador, disabled=bloqueado,
                  on_click=_pedir, args=("retomar", chave, item["revisao"], menu[item["etapa"] - 1]))
    with st.expander("Descartar esta cópia"):
        aceita = st.checkbox("Confirmo a exclusão apenas desta cópia", key="excluir_" + identificador)
        st.button("Confirmar descarte", disabled=not aceita, key="confirmar_" + identificador,
                  on_click=_pedir, args=("excluir", chave, item["revisao"]))
