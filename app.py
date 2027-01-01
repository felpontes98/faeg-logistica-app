"""FAEG — ponto de entrada Streamlit.

Interface em faeg_app/pages; regras de operação preservadas em faeg_app/core;
relatórios em faeg_app/reporting e identidade visual em faeg_app/theme.
"""

import streamlit as st

# Deve ocorrer antes dos demais comandos Streamlit.
st.set_page_config(
    page_title="FAEG - Gestão Logística e Operacional",
    page_icon="🚚",
    layout="wide",
    initial_sidebar_state="auto",
)

from faeg_app.acesso import Google, exigir_acesso, lateral

provedor = Google()
conta, vencimento = exigir_acesso(provedor)

from faeg_app.virada import exigir_liberacao
from faeg_app import ambientes
provedor.ambiente = ambientes.escolher(provedor)
exigir_liberacao(provedor)

from faeg_app.bootstrap import exigir_esquema_compativel
from faeg_app.context import PageContext
from faeg_app.core import carregar_estado_viagem, carregar_listas_base, preparar_modelo
from faeg_app.layout import render_cabecalho_lateral, render_sidebar, render_top_context
from faeg_app.vinculos_ui import preparar_vinculos, focar_etapa
from faeg_app.theme import aplicar_tema
from faeg_app.cep import consultar_viacep
from faeg_app.pages.etapa_01_frota import render as render_etapa_01
from faeg_app.pages.etapa_02_frete_documentos import render as render_etapa_02
from faeg_app.pages.etapa_03_cliente import render as render_etapa_03
from faeg_app.pages.etapa_04_negociacao_recebimentos import render as render_etapa_04
from faeg_app.pages.etapa_05_coleta import render as render_etapa_05
from faeg_app.pages.etapa_06_entrega import render as render_etapa_06
from faeg_app.pages.etapa_07_despesas import render as render_etapa_07
from faeg_app.pages.etapa_08_fechamento import render as render_etapa_08
from faeg_app.pages.etapa_09_relatorios import render as render_etapa_09
from faeg_app.pages.etapa_10_consultas import render as render_etapa_10
from faeg_app.pages.etapa_11_cadastros import render as render_etapa_11

# As migrações são manuais. Bloquear a abertura antes de ler as fichas.
engine = ambientes.motor_atual()
from faeg_app.gravacao import controles_pendencia, verificar_pendencia

exigir_esquema_compativel()
verificar_pendencia(st, engine)
aplicar_tema()
render_cabecalho_lateral()
ambientes.identificar()
ambientes.controle_troca()

from faeg_app.recuperacao_ui import processar_pedido, proteger_ficha
from faeg_app.painel import exibir_inicio

processar_pedido()
preparar_modelo()

# Dados de referência compartilhados pelas 11 etapas da interface.
if ("_pedido_coleta" in st.session_state or st.session_state.pop("_reler_cadastros", False)
        or st.session_state.get("loaded_viagem_id") != st.session_state.get("viagem_ativa_id", 0)):
    carregar_listas_base.clear()
motoristas_db, veiculos_db, clientes_db, locais_db, fornecedores_db, viagens_db = carregar_listas_base()
if "viagem_ativa_id" not in st.session_state:
    st.session_state["viagem_ativa_id"] = 0
viagem_sel_id = st.session_state["viagem_ativa_id"]
carregar_estado_viagem(viagem_sel_id, viagens_db)
modelo = st.session_state.pop("_modelo_lido", None)
if modelo and not viagem_sel_id:
    from faeg_app.modelos_frete import preencher
    try:
        preencher(st.session_state["form_data"], modelo, clientes_db, locais_db)
    except ValueError as exc:
        st.warning(str(exc))
    else:
        st.info("Nova ficha a partir do modelo. Revise carga e destino, confirme a coleta na etapa 3 "
                "e escolha a execução na etapa 5. A numeração definitiva será atribuída ao salvar.")

ctx = PageContext(
    motoristas_db=motoristas_db,
    veiculos_db=veiculos_db,
    clientes_db=clientes_db,
    locais_db=locais_db,
    fornecedores_db=fornecedores_db,
    viagens_db=viagens_db,
    viagem_sel_id=viagem_sel_id,
)
preparar_vinculos(ctx)
aba_ativa, ctx.prox_cod_sidebar, ctx.menu_itens = render_sidebar(ctx)
lateral(provedor, conta, vencimento)
if aba_ativa is None:
    proteger_ficha()
    with st.container(key="painel_operacional"):
        exibir_inicio(ctx)
    controles_pendencia(st)
    st.stop()
if aba_ativa != "10. Consultas Gerais":
    render_top_context(ctx)

# Roteamento das 11 etapas na ordem do processo operacional.
RENDERERS = {
    '1. Frota FAEG': render_etapa_01,
    '2. Frete e Docs': render_etapa_02,
    '3. Cliente': render_etapa_03,
    '4. Negociação / Pgto': render_etapa_04,
    '5. Coleta (Origem)': render_etapa_05,
    '6. Entrega (Destino)': render_etapa_06,
    '7. Despesas de Viagem': render_etapa_07,
    '8. Fechamento Final': render_etapa_08,
    '9. Relatórios / Exportar': render_etapa_09,
    '10. Consultas Gerais': render_etapa_10,
    '11. Cadastros Gerais': lambda contexto: render_etapa_11(contexto, consultar_cep=consultar_viacep),
}

numero = ctx.menu_itens.index(aba_ativa) + 1
with st.container(border=True, key=f"etapa_frete_{numero}"):
    st.markdown('<div class="main-card-marker"></div>', unsafe_allow_html=True)
    RENDERERS[aba_ativa](ctx)
proteger_ficha(numero)
focar_etapa(numero)
controles_pendencia(st)
