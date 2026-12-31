"""Transição da instalação FAEG. Não troca credenciais nem escreve no banco."""
from datetime import datetime, timedelta, timezone
import re
from threading import Lock

import streamlit as st
from sqlalchemy import event

# A migração será manual. Nenhum horário ou Secret pode reativar a virada.
VIRADA_AUTOMATICA = False
BRASILIA = timezone(timedelta(hours=-3))
PAUSA = datetime(2026, 12, 31, 18, tzinfo=BRASILIA)
ABERTURA = datetime(2027, 1, 1, 0, 5, tzinfo=BRASILIA)
INTERVALO_SEGUNDOS = 15
_registro = Lock()


def agora():
    return datetime.now(timezone.utc)


def fase(hora):
    if not VIRADA_AUTOMATICA or hora < PAUSA:
        return "origem"
    return "manutencao" if hora < ABERTURA else "producao"


def conferir_destino(conexao, preparo):
    """A conferência final atesta a carga inicial. Não exigir base vazia após o primeiro uso."""
    if not VIRADA_AUTOMATICA or not preparo or not re.fullmatch("[0-9a-f]{64}", preparo.get("backup_sha256", "")):
        return False
    url = conexao.engine.url
    if (url.get_backend_name() != "postgresql" or not url.host
            or url.host != preparo.get("servidor")
            or not url.database or url.database != preparo.get("banco")
            or not url.database.endswith("_producao_2027")
            or not url.username or url.username != preparo.get("usuario")
            or not url.username.endswith("_app_producao_2027")
            or not conexao.connection.driver_connection.pgconn.ssl_in_use):
        return False
    banco, usuario, relogio, esquema = conexao.exec_driver_sql(
        "SELECT current_database(), current_user, clock_timestamp(), current_schema()"
    ).one()
    return (banco == url.database and usuario == url.username and esquema == "public"
            and fase(relogio) == fase(agora()))


def _origem_atual(url):
    return (url.get_backend_name() == "postgresql" and url.database == "neondb"
            and "virada_2027" not in st.secrets)


def _proteger_gravacao(sessao):
    if not VIRADA_AUTOMATICA:
        if _origem_atual(sessao.get_bind().url):
            return
        raise RuntimeError("Operação bloqueada. Confira a conexão da base atual.")
    # Uma aba pode ter iniciado a execução antes do bloqueio. Verificar de novo
    # na transação de escrita, inclusive quando o Streamlit executa um callback.
    hora = agora()
    if (hora < PAUSA and "virada_2027" not in st.secrets
            and not (sessao.get_bind().url.database or "").endswith("_producao_2027")):
        return
    if hora >= ABERTURA and conferir_destino(sessao.connection(), st.secrets.get("virada_2027")):
        return
    raise RuntimeError("Operação bloqueada durante a virada. Reabra a ficha após a liberação.")


def _instalar_protecao(fabrica):
    with _registro:
        if not event.contains(fabrica, "before_commit", _proteger_gravacao):
            event.listen(fabrica, "before_commit", _proteger_gravacao)


def _aguardar():
    # O Streamlit também chama o fragmento ao montar a página. A conferência
    # já ocorreu nessa execução. Só no próximo ciclo revalidamos a sessão
    # e o destino, evitando uma sequência de recargas em caso de falha.
    primeira_execucao = True

    @st.fragment(run_every=INTERVALO_SEGUNDOS)
    def verificar():
        nonlocal primeira_execucao
        if not primeira_execucao and agora() >= ABERTURA:
            st.rerun()
        primeira_execucao = False
        st.caption("Com esta tela aberta, a liberação é verificada automaticamente "
                   f"a cada {INTERVALO_SEGUNDOS} segundos.")

    verificar()


def _manutencao(provedor, pronta):
    from faeg_app.versao import identificacao

    with st.container(border=True):
        st.caption("FAEG   /   GESTÃO LOGÍSTICA")
        st.subheader("Preparando a operação de 2027")
        if agora() < ABERTURA:
            st.write("Os lançamentos estão pausados. A abertura está prevista para "
                     "**01/01/2027 às 00h05**, no horário de Brasília.")
            if pronta:
                st.success("Conexão de produção conferida. Aguardando o horário de abertura.")
            else:
                st.info("Conferência de produção em andamento.")
        else:
            st.warning("A conferência de produção ainda não foi concluída. "
                       "Os lançamentos continuam bloqueados. Avise o responsável.")
        _aguardar()
        if st.button("Verificar novamente", key="virada_verificar"):
            st.rerun()
        if st.button("Sair da conta", key="virada_sair"):
            from faeg_app.acesso import sair
            sair(provedor)
        st.caption(identificacao())
    st.stop()


def exigir_liberacao(provedor):
    """Executar após o login a cada interação, antes de carregar cadastros e relatórios."""
    periodo = fase(agora())
    estado = st.session_state
    if estado.get("_periodo_faeg") != periodo:
        # Descartar seleções e formulários da base anterior, inclusive em abas antigas.
        if periodo != "origem" or estado.get("_periodo_faeg") in ("manutencao", "producao"):
            conta = estado["_conta_faeg"]
            estado.clear()
            estado["_conta_faeg"] = conta
        estado["_periodo_faeg"] = periodo

    if not VIRADA_AUTOMATICA:
        try:
            from database.connection import SessionLocal, engine
            _instalar_protecao(SessionLocal)
            if _origem_atual(engine.url):
                return
        except Exception:
            pass  # Não exibir detalhes de conexão na interface.
        st.error("Acesso bloqueado. Confira a configuração da base atual.")
        st.stop()

    pronta = False
    try:
        from database.connection import SessionLocal, engine
        _instalar_protecao(SessionLocal)
        if (periodo == "origem" and "virada_2027" not in st.secrets
                and not (engine.url.database or "").endswith("_producao_2027")):
            return
        preparo = st.secrets.get("virada_2027")
        if preparo:
            with engine.connect() as conexao:
                pronta = conferir_destino(conexao, preparo)
    except Exception:
        # Falhas de configuração ou do provedor podem conter dados sensíveis.
        pronta = False
    if periodo != "producao" or not pronta:
        _manutencao(provedor, pronta)
