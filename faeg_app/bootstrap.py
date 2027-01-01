"""Conferência de metadados na abertura. Nenhuma migração é executada aqui."""
import streamlit as st
from sqlalchemy import JSON, Date, DateTime, Integer, LargeBinary, Numeric, String, Text, Time, VARCHAR, inspect
from sqlalchemy.exc import SQLAlchemyError

from database.connection import Base
from faeg_app.ambientes import chave_cache, motor_atual

from database import models  # Registra os modelos em Base.metadata.
from faeg_app.contrato_gravacoes import problema_v024


JANELA = ("janela_entrega_inicio", "janela_entrega_fim")


def conferir_estrutura(inspetor, tabelas):
    """Conferir o contrato completo com o papel que executa a aplicação."""
    return (_conferir_colunas(inspetor, tabelas)
            and "registros_gravacao" in tabelas and not problema_v024(inspetor))


def _conferir_colunas(inspetor, tabelas):
    if inspetor.dialect.name == "postgresql" and inspetor.default_schema_name != "public":
        return False
    catalogo = inspetor.get_multi_columns(filter_names=list(tabelas))
    for nome, tabela in tabelas.items():
        campos = {c["name"]: c for c in catalogo.get((None, nome), ())}
        if not set(tabela.columns.keys()).issubset(campos):
            return False
        for chave, esperado, tamanho in (("data_operacao", Date, None),
                                         ("referencia_cadastral", JSON, None),
                                         ("justificativa_semelhanca", VARCHAR, 200),
                                         ("observacao_interna", VARCHAR, 1000),
                                         ("referencia_comprovante", VARCHAR, 120)):
            if chave in tabela.columns:
                coluna = campos[chave]
                tipo = coluna["type"]
                if (not isinstance(tipo, esperado) or not coluna.get("nullable")
                        or coluna.get("default") is not None or getattr(tipo, "length", None) != tamanho):
                    return False
        if nome == "registros_gravacao":
            if inspetor.get_pk_constraint(nome).get("constrained_columns") != ["codigo"]:
                return False
            for chave, esperado, tamanho in (("codigo", VARCHAR, 32), ("titular", VARCHAR, 64),
                                            ("destino", VARCHAR, 64), ("operacao", VARCHAR, 32),
                                            ("referencia", Integer, None), ("instante", DateTime, None),
                                            ("xid", VARCHAR, 20), ("situacao", VARCHAR, 10)):
                coluna = campos[chave]
                tipo = coluna["type"]
                if (coluna.get("nullable") != (chave in ("referencia", "xid"))
                        or not isinstance(tipo, esperado) or getattr(tipo, "length", None) != tamanho
                        or getattr(tipo, "timezone", False) or coluna.get("default") is not None):
                    return False
        if nome == "copias_preenchimento":
            if inspetor.get_pk_constraint(nome).get("constrained_columns") != ["codigo"]:
                return False
            for chave, esperado, tamanho in (("codigo", VARCHAR, 32), ("titular", VARCHAR, 64),
                                             ("revisao", Integer, None), ("atualizado_em", DateTime, None),
                                             ("conteudo", Text, None)):
                coluna = campos[chave]
                tipo = coluna["type"]
                if (coluna.get("nullable") or not isinstance(tipo, esperado)
                        or getattr(tipo, "length", None) != tamanho or getattr(tipo, "timezone", False)):
                    return False
        if nome == "recebimentos_frete":
            vinculo = campos.get("id_conjunto", {})
            if not isinstance(vinculo.get("type"), Integer) or not vinculo.get("nullable"):
                return False
        if nome == "recebimentos_conjuntos":
            if not isinstance(campos["arquivo"]["type"], LargeBinary):
                return False
            total = campos["valor_total"]["type"]
            if not isinstance(total, Numeric) or (total.precision, total.scale) != (12, 2):
                return False
        if nome in ("viagens", "recebimentos_frete"):
            campo = "motivo_cancelamento" if nome == "viagens" else "total_comprovante_pix"
            coluna = campos.get(campo, {})
            tipo = coluna.get("type")
            if not coluna.get("nullable") or any(coluna.get(k) is not None for k in ("default", "computed", "identity")):
                return False
            if nome == "viagens":
                if not isinstance(tipo, VARCHAR) or tipo.length != 200:
                    return False
            elif not isinstance(tipo, Numeric) or (tipo.precision, tipo.scale) != (12, 2):
                return False
        if nome == "viagens":
            execucao = campos.get("execucao_coleta")
            if (not execucao or type(execucao.get("type")) not in (String, VARCHAR)
                    or execucao["type"].length != 12 or not execucao.get("nullable")
                    or any(execucao.get(k) is not None for k in ("default", "computed", "identity"))):
                return False
            for chave in JANELA:
                coluna = campos.get(chave)
                if not coluna or not coluna["nullable"] or coluna.get("default") is not None:
                    return False
                tipo = coluna["type"]
                if (not isinstance(tipo, Time) or tipo.timezone
                        or getattr(tipo, "precision", None) not in (None, 6)
                        or coluna.get("computed") is not None or coluna.get("identity") is not None):
                    return False
    return "viagens" in tabelas


@st.cache_resource(show_spinner=False, ttl=60)
def _verificar_colunas(ambiente, _motor):
    # Só armazenar sucesso. Uma falha deve poder ser reavaliada na próxima tentativa.
    if not _conferir_colunas(inspect(_motor), Base.metadata.tables):
        raise ValueError("Estrutura incompatível com V018 a V024")
    return True


def exigir_esquema_compativel():
    try:
        motor = motor_atual()
        _verificar_colunas(chave_cache(), motor)
        # A concessão do papel pode mudar com a sessão aberta. Não guardar
        # permissões, índice ou CHECK no cache compartilhado de metadados.
        with motor.connect() as conn:
            problema = problema_v024(inspect(conn))
    except (SQLAlchemyError, OSError, ValueError, NotImplementedError):
        problema = "Confira a conexão, o ambiente e as migrações de V018 a V024."
    if problema:
        st.error("Abertura bloqueada. Não foi possível validar a V024. " + problema)
        st.button("Verificar novamente", key="verificar_estrutura")
        st.stop()
