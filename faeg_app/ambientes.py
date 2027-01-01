"""Escolha explícita após o Google. Cada aba tem uma única base autorizada."""
from functools import lru_cache, wraps

import streamlit as st
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

OFICIAL = "producao"
TESTE = "homologacao"


def pedido(valores, anterior=None):
    """Não deduzir produção se o retorno do login perder o parâmetro."""
    if not valores:
        return anterior
    if valores != ["teste"]:
        raise ValueError("Identificação de ambiente inválida.")
    if anterior and anterior != TESTE:
        raise ValueError("Abra o link de testes em outra aba. Esta aba é de produção.")
    return TESTE


def escolher(provedor):
    if not provedor.virada_faeg:
        return None
    valores = st.query_params.get_all("ambiente")
    if "ambiente_teste" not in st.secrets:
        if (valores or st.session_state.get("_duplo_faeg") or
                st.secrets.get("auth", {}).get("redirect_uri") == "https://faegsolucoes.streamlit.app/oauth2callback"):
            st.error("Ambiente de testes indisponível. Abra uma nova aba após conferir o link.")
            st.stop()
        return None
    try:
        escolha = pedido(valores, st.session_state.get("_periodo_faeg"))
    except ValueError as erro:
        st.error(str(erro))
        st.stop()
    if escolha:
        return escolha
    # O Google e o controle de acesso do Streamlit podem retornar à raiz.
    from faeg_app.acesso import painel_entrada, sair

    escolha_inicial = st.empty()
    with escolha_inicial.container(), painel_entrada(
        "Onde você quer entrar?",
        "Você pode trocar de ambiente pelo menu lateral sem sair da conta.",
        ambientes=True,
    ):
        real = st.button("**Operação oficial**  \nFretes, cadastros e recebimentos reais.",
                         key="entrar_oficial", icon=":material/local_shipping:", width="stretch")
        teste = st.button("**Ambiente de testes**  \nExperimente sem alterar os dados oficiais.",
                          key="entrar_testes", icon=":material/science:", width="stretch")
        if st.button("Sair da conta", key="sair_escolha", icon=":material/logout:", type="tertiary"):
            sair(provedor)
            st.stop()
    if real or teste:
        escolha_inicial.empty()
        if teste:
            st.query_params["ambiente"] = "teste"
            return TESTE
        return OFICIAL
    st.stop()


@lru_cache(maxsize=2)
def _segundo_banco(url):
    # A URL é privada e vem apenas do servidor, nunca do link.
    motor = create_engine(url, pool_pre_ping=True, pool_recycle=300, pool_size=4, max_overflow=2)
    return motor, sessionmaker(autocommit=False, autoflush=False, bind=motor)


def banco_teste():
    from faeg_app.virada import _autorizacao
    url = make_url(st.secrets["ambiente_teste"]["url"])
    if url.drivername != "postgresql+psycopg" or not _autorizacao(url, False):
        raise ValueError("Confira o acesso ao ambiente de testes.")
    return _segundo_banco(url)


def _base():
    from database import connection as db
    from faeg_app.virada import _autorizacao, _vinculo, gerenciado
    if not gerenciado(db.engine.url):
        return db.engine, db.SessionLocal, "local"
    estado = st.session_state
    fase = estado.get("_periodo_faeg")
    if fase not in (OFICIAL, TESTE):
        raise ValueError("Confirme o ambiente antes de consultar dados.")
    if fase == TESTE and db.engine.url.database == "faeg_oficial":
        motor, abrir = banco_teste()
    else:
        motor, abrir = db.engine, db.SessionLocal
    autorizacao = _autorizacao(motor.url, fase == OFICIAL)
    vinculo = _vinculo(estado, autorizacao)
    if not vinculo or vinculo != estado.get("_liberacao_faeg"):
        raise ValueError("A configuração mudou. Abra o sistema novamente.")
    return motor, abrir, autorizacao


def sessao():
    return _base()[1]()


def motor_atual():
    return _base()[0]


def chave_cache():
    return _base()[2]


def por_base(func):
    """O primeiro argumento participa obrigatoriamente da chave do Streamlit."""
    cache = st.cache_data(ttl=300, show_spinner=False)(func)

    @wraps(func)
    def executar(*args, **kwargs):
        return cache(chave_cache(), *args, **kwargs)

    executar.clear = cache.clear
    return executar


def arquivo(nome):
    return "TESTE_" + nome if st.session_state.get("_periodo_faeg") == TESTE else nome


def identificar():
    if not st.session_state.get("_duplo_faeg"):
        return
    if st.session_state.get("_periodo_faeg") == TESTE:
        st.html("""
        <style>
        [data-testid="stHeader"] {border-bottom: 4px solid #d49100 !important;}
        [data-testid="stHeader"]::after {content:"TESTES";position:absolute;left:50%;top:12px;
            transform:translateX(-50%);background:#ffcd52;color:#192d3b;font:bold 12px system-ui;
            padding:5px 13px;border-radius:6px;letter-spacing:1px;pointer-events:none;}
        [data-testid="stSidebar"] {border-right: 4px solid #ffcd52 !important;}
        @media (max-width: 48rem) {
            /* Reservar uma linha abaixo da barra, inclusive para o administrador. */
            [data-testid="stHeader"]::after {
                top:100%;left:0;transform:none;width:100%;padding:0;
                line-height:18px;text-align:center;border-radius:0;font-size:11px;
            }
            [data-testid="stMain"] {scroll-padding-top:5rem !important;}
            [data-testid="stMainBlockContainer"] {padding-top:4.6rem !important;}
        }
        </style>
        <div role="status" style="background:var(--alert-bg, #fff1c5);color:var(--alert-ink, #563a00);padding:9px 14px;
          border-left:4px solid #c08309;border-radius:6px;font-size:14px;">
        <b>TESTES</b> · As alterações ficam somente na base de testes.</div>
        """)
        with st.sidebar.container(key="ambiente_atual_testes"):
            st.warning("TESTES · Base separada")
    else:
        with st.sidebar.container(key="ambiente_atual_oficial"):
            st.caption("OFICIAL · Operações reais")


def _trocar(estado, parametros, origem):
    from faeg_app.gravacao import PENDENTE

    if (not estado.get("_duplo_faeg") or not estado.get("_conta_faeg")
            or origem not in (OFICIAL, TESTE) or origem != estado.get("_periodo_faeg")
            or estado.get(PENDENTE) or estado.get("_troca_pendente")):
        raise ValueError("Conclua a operação atual e confira o ambiente antes de trocar.")
    destino = TESTE if origem == OFICIAL else OFICIAL
    conta = estado["_conta_faeg"]
    if destino == TESTE:
        parametros["ambiente"] = "teste"
    elif "ambiente" in parametros:
        del parametros["ambiente"]
    # Não transportar autorizações, protocolos, formulários, arquivos ou escolhas.
    # O próximo ciclo valida novamente a conta, a conexão e o perfil do destino.
    estado.clear()
    estado.update(_conta_faeg=conta, _periodo_faeg=destino, _duplo_faeg=True)


def _limpar_confirmacao(chave):
    st.session_state[chave] = False


def _seletor_ambiente():
    """Abertura e confirmação locais. Só a troca efetiva recarrega a aplicação."""
    estado = st.session_state
    origem = estado["_periodo_faeg"]
    real = origem == TESTE
    atual, destino = ("Testes", "Oficial") if real else ("Oficial", "Testes")
    chave = f"troca_confirma_{origem}"
    with st.popover("Trocar ambiente", icon=":material/swap_horiz:",
                    key=f"seletor_{origem}", width="stretch",
                    on_change=_limpar_confirmacao, args=(chave,)):
        st.html(f"""
        <div class="faeg-troca">
          <div><small>Atual</small><strong>{atual}</strong></div>
          <span aria-hidden="true">→</span>
          <div class="para-{destino.lower()}"><small>Destino</small><strong>{destino}</strong></div>
        </div>
        """)
        if real:
            st.warning("No Oficial, os lançamentos são reais.")
        else:
            st.caption("Os lançamentos em Testes ficam separados do Oficial.")
        st.write("Salve a ficha ou guarde um rascunho antes de trocar.")
        confirmado = st.checkbox("Posso descartar o que não salvei", key=chave)
        avancar = st.button(
            "Ir para o Oficial" if real else "Ir para Testes", type="primary",
            key=f"troca_ir_{origem}", width="stretch", disabled=not confirmado,
        )
        if avancar and confirmado:
            try:
                _trocar(estado, st.query_params, origem)
            except ValueError as erro:
                st.warning(str(erro))
            else:
                st.rerun()


def controle_troca():
    if st.session_state.get("_duplo_faeg"):
        with st.sidebar:
            st.fragment(_seletor_ambiente)()
