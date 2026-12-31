"""Gravações da interface com consulta do resultado, sem reenvio automático."""
from contextlib import contextmanager
from functools import wraps

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError


class Conflito(ValueError):
    """Mensagem operacional que pode ser mostrada ao usuário."""


class GravacaoBloqueada(Conflito):
    """O controle manual impediu a transação antes do COMMIT."""


class EdicaoDesatualizada(Conflito):
    """Somente uma ficha alterada exige reabertura, não uma falha de conexão."""


PENDENTE = "_gravacao_pendente"
AVISO = ("Gravação sem confirmação. Não repita o lançamento nem feche esta aba. "
         "Ao voltar a conexão, use Consultar resultado da gravação.")


def versao(objeto):
    """Valores originais, inclusive nulos. Comparação restrita à sessão."""
    if objeto is None:
        return None
    return tuple(getattr(objeto, c.key) for c in objeto.__mapper__.column_attrs)


def versao_frete(viagem):
    ciclo = viagem.ciclo
    individual = viagem.financeiro_frete
    return (versao(viagem), versao(ciclo), versao(individual),
            versao(ciclo.financeiro) if ciclo and individual is None else None)


def conferir(original, atual, nome):
    if original != atual:
        raise EdicaoDesatualizada(
            f"{nome} mudou desde a abertura. A gravação foi bloqueada. "
            "Confira a versão atual antes de refazer a alteração.")


def bloquear(db):
    # A FAEG tem poucos operadores. Uma trava curta por transação mantém a
    # mesma ordem inclusive em comandos que alteram frete, ciclo e despesas.
    # Nenhum bloqueio permanece durante a digitação ou nas telas de consulta.
    dialeto = db.get_bind().dialect.name
    if dialeto == "postgresql":
        db.execute(text("SET LOCAL lock_timeout = '5s'"))
        db.execute(text("SELECT pg_advisory_xact_lock(19412204)"))
    elif dialeto == "sqlite":
        db.execute(text("BEGIN IMMEDIATE"))


@contextmanager
def escrita(abrir, estado):
    if estado.get(PENDENTE):
        raise Conflito(AVISO)
    with abrir() as db:
        bloquear(db)
        yield db  # Ao sair sem confirmar, Session.close desfaz a transação.


def _destino(engine):
    url = engine.url
    return (url.host, url.port, url.database, url.username)


def resultado(engine, pedido):
    """Em dúvida, manter a pendência. Nunca inferir falha pela falta de um registro."""
    if pedido["destino"] != _destino(engine):
        return None
    try:
        if pedido.get("codigo"):
            from faeg_app import registros
            situacao = registros.consultar(engine, pedido["titular"], pedido["codigo"])
            return {"confirmada": "committed", "desfeita": "aborted"}.get(situacao)
        if not pedido.get("xid"):
            return None
        with engine.connect() as conn:
            return conn.scalar(text("SELECT pg_xact_status(CAST(:xid AS xid8))"),
                               {"xid": pedido["xid"]})
    except (SQLAlchemyError, OSError):
        return None


def confirmar(db, estado, *, operacao=None, referencia=None, **apos_confirmacao):
    """Capturar o resultado antes do COMMIT. Nunca repetir uma escrita incerta."""
    if estado.get(PENDENTE):
        raise Conflito(AVISO)
    db.expire_on_commit = False
    db.flush()
    engine = db.get_bind()
    postgres = engine.dialect.name == "postgresql"
    xid = db.scalar(text("SELECT pg_current_xact_id()::text")) if postgres else None
    pedido = dict(xid=xid, destino=_destino(engine), aplicar=apos_confirmacao)
    if operacao and estado.get("_conta_faeg"):
        from faeg_app import registros
        registros.preparar(db, estado, pedido, operacao, referencia)
    try:
        db.commit()
    except (GravacaoBloqueada, IntegrityError):
        raise
    except Exception:
        # Um erro no retorno do COMMIT não significa que a escrita falhou.
        estado[PENDENTE] = pedido
        try:
            db.close()
        except (SQLAlchemyError, OSError):
            pass  # O resultado será consultado em outra conexão.
        situacao = resultado(engine, pedido)
        if situacao not in ("committed", "aborted"):
            raise Conflito(AVISO) from None
        estado.pop(PENDENTE, None)
        if situacao == "aborted":
            raise Conflito("O banco desfez a operação. Revise os dados e tente novamente.") from None
    estado.update(apos_confirmacao)


def exibir_protocolo(st, protocolo):
    """O botão nativo de cópia do Streamlit recebe apenas o código público curto."""
    st.code(protocolo[:10], language=None)


def controles_pendencia(st):
    if st.session_state.get(PENDENTE):
        st.button("Consultar resultado da gravação", key="consultar_gravacao",
                  help="Apenas consulta a transação anterior, sem repetir a gravação.")
        if st.session_state[PENDENTE].get("codigo"):
            protocolo = st.session_state[PENDENTE]["codigo"][:10]
            st.caption(f"Protocolo {protocolo} · Consulte Minhas gravações no painel com a mesma conta, "
                       "inclusive em outro dispositivo.")
            exibir_protocolo(st, protocolo)
        else:
            st.caption("Sem protocolo disponível. A ausência de um código não comprova falha.")
        st.caption("Quem iniciou o lançamento deve conferir o histórico. Se a dúvida persistir, "
                   "procure o responsável da operação ou, para pagamentos e despesas, o financeiro.")


def verificar_pendencia(st, engine):
    pedido = st.session_state.get(PENDENTE)
    if not pedido:
        return
    if pedido.get("titular"):
        from faeg_app.registros import titular
        if not st.session_state.get("_conta_faeg") or pedido["titular"] != titular(st.session_state):
            st.warning("A gravação pertence a outra conta. Entre novamente para conferir.")
            st.stop()
            return
    situacao = resultado(engine, pedido)
    if situacao not in ("committed", "aborted"):
        st.warning(AVISO)
        controles_pendencia(st)
        st.stop()
        return
    st.session_state.pop(PENDENTE)
    if situacao == "committed":
        st.session_state.update(pedido["aplicar"])
        limpar_consultas()
        st.toast("Gravação confirmada pelo banco. Não reenvie o lançamento.")
    else:
        st.toast("A operação foi desfeita. Confira os campos antes de tentar novamente.")
    # Descartar o evento que motivou a consulta, inclusive outro clique em salvar.
    st.rerun()


def limpar_consultas():
    from faeg_app import core
    core.carregar_listas_base.clear()
    core.carregar_todos_recebimentos.clear()
    core.carregar_recebimentos_viagem.clear()
    core.limpar_caches_atribuicao()


def proteger(funcao):
    """Não mostrar SQL, parâmetros ou detalhes do provedor na interface."""
    @wraps(funcao)
    def executar(*args, **kwargs):
        import streamlit as st
        try:
            return funcao(*args, **kwargs)
        except Conflito as erro:
            limpar_consultas()
            st.warning(str(erro))
        except (SQLAlchemyError, OSError):
            st.error("Não foi possível concluir a operação. Confira o histórico antes de repetir.")
    return executar
