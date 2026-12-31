"""Liberação explícita da instalação FAEG. Nunca migra dados nem troca a conexão."""
from hashlib import sha256
from re import fullmatch
from threading import Lock

import streamlit as st
from sqlalchemy import event, inspect

from faeg_app.gravacao import GravacaoBloqueada, PENDENTE

OFICIAL = ("faeg_oficial", "faeg_app_oficial")
HOMOLOGACAO = ("faeg_homologacao", "faeg_app_homologacao")
LEGADO = {"neondb", "faeg_producao_2027"}
BLOQUEIO = "Operação bloqueada. Confira a liberação manual com o responsável antes de continuar."
_registro = Lock()


def gerenciado(url):
    return url.database in {OFICIAL[0], HOMOLOGACAO[0], *LEGADO}


def _autorizacao(url, oficial):
    """A configuração atesta o backup já restaurado e conferido pelo responsável."""
    if "virada_2027" in st.secrets:
        return None
    secao = "ambiente_teste" if not oficial and "ambiente_teste" in st.secrets else "migracao_manual"
    preparo = st.secrets.get(secao)
    if not preparo or preparo.get("liberada") is not True:
        return None
    banco, usuario = OFICIAL if oficial else HOMOLOGACAO
    resumo = preparo.get("backup_sha256")
    porta = preparo.get("porta", 5432)
    if (url.get_backend_name() != "postgresql" or not url.host
            or url.host != preparo.get("servidor")
            or type(porta) is not int or (url.port or 5432) != porta
            or url.database != banco or preparo.get("banco") != banco
            or url.username != usuario or preparo.get("usuario") != usuario
            or not isinstance(resumo, str) or not fullmatch("[0-9a-f]{64}", resumo)
            or url.query.get("sslmode") != "verify-full"
            or url.query.get("channel_binding") != "require"
            or set(url.query) - {"sslmode", "sslrootcert", "channel_binding",
                                "connect_timeout", "application_name"}):
        return None
    return sha256(repr((url.host, porta, banco, usuario, resumo)).encode()).hexdigest()


def _identidade(conexao):
    if not conexao.connection.driver_connection.pgconn.ssl_in_use:
        return False
    url = conexao.engine.url
    identidade = conexao.exec_driver_sql("""
        SELECT current_database(), current_user, session_user, current_schema(),
               current_setting('transaction_read_only') = 'off',
               NOT (rolsuper OR rolcreatedb OR rolcreaterole OR rolreplication OR rolbypassrls
                    OR has_database_privilege(current_database(), 'CREATE')
                    OR has_schema_privilege('public', 'CREATE'))
        FROM pg_catalog.pg_roles WHERE rolname = current_user
    """).one()
    return tuple(identidade) == (url.database, url.username, url.username, "public", True, True)


def _vinculo(estado, autorizacao):
    conta = estado.get("_conta_faeg")
    if not conta or not autorizacao:
        return None
    return sha256(repr((conta, autorizacao)).encode()).hexdigest()


def _contrato_valido(conexao):
    from faeg_app.contrato_gravacoes import problema_v024
    return not problema_v024(inspect(conexao))


def exigir_gravacao(conexao, estado):
    """Revalidar a conexão efetiva da reserva e a da transação principal."""
    try:
        fase = estado.get("_periodo_faeg")
        if fase in ("producao", "homologacao"):
            chave = _autorizacao(conexao.engine.url, fase == "producao")
            vinculo = _vinculo(estado, chave)
            if (vinculo and vinculo == estado.get("_liberacao_faeg")
                    and _identidade(conexao) and _contrato_valido(conexao)):
                return
    except Exception:
        # A exceção do driver ou dos Secrets pode conter dados de conexão.
        raise GravacaoBloqueada(BLOQUEIO) from None
    raise GravacaoBloqueada(BLOQUEIO)


def _proteger_gravacao(sessao):
    exigir_gravacao(sessao.connection(), st.session_state)


def _instalar_protecao(fabrica):
    with _registro:
        if not event.contains(fabrica, "before_commit", _proteger_gravacao):
            event.listen(fabrica, "before_commit", _proteger_gravacao)


def _bloquear(provedor):
    st.warning("Acesso pausado. A liberação manual da base ainda não foi confirmada.")
    st.caption("Os dados da outra base não serão transferidos por esta tela.")
    if st.button("Verificar novamente", key="liberacao_verificar"):
        st.rerun()
    if st.button("Sair da conta", key="liberacao_sair"):
        from faeg_app.acesso import sair
        sair(provedor)
    st.stop()


def exigir_liberacao(provedor):
    """Chamar depois da autenticação e antes de consultar fichas ou protocolos."""
    estado = st.session_state
    escolha = getattr(provedor, "ambiente", None)
    if escolha is not None and (
        not provedor.virada_faeg or escolha not in ("producao", "homologacao")
        or "ambiente_teste" not in st.secrets
        or estado.get("_periodo_faeg") not in (None, escolha)
    ):
        return _bloquear(provedor)
    oficial = provedor.virada_faeg and escolha != "homologacao"
    autorizado = False
    try:
        from database.connection import SessionLocal, engine
        if (not oficial and not gerenciado(engine.url) and "_liberacao_faeg" not in estado
                and "migracao_manual" not in st.secrets and "virada_2027" not in st.secrets):
            return  # Instalação independente, fora do fluxo da FAEG.
        if escolha == "homologacao":
            from faeg_app.ambientes import banco_teste
            engine, SessionLocal = banco_teste()
        _instalar_protecao(SessionLocal)
        chave = _autorizacao(engine.url, oficial)
        vinculo = _vinculo(estado, chave)
        if vinculo:
            with engine.connect() as conexao:
                autorizado = _identidade(conexao)
    except Exception:
        autorizado = False
    if not autorizado:
        return _bloquear(provedor)

    fase = "producao" if oficial else "homologacao"
    if estado.get("_liberacao_faeg") != vinculo or estado.get("_periodo_faeg") != fase:
        # Uma aba anterior não pode reaplicar seleções ou interpretar uma baixa
        # da base antiga pelo identificador de uma nova operação.
        if estado.get(PENDENTE):
            st.warning("Há uma gravação de outra sessão ou base. Confira o histórico de origem antes de prosseguir.")
            return _bloquear(provedor)
        conta = estado["_conta_faeg"]
        estado.clear()
        estado.update(_conta_faeg=conta, _periodo_faeg=fase, _liberacao_faeg=vinculo)
    if escolha is not None:
        estado["_duplo_faeg"] = True
