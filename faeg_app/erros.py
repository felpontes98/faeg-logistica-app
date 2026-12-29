"""Apresentação segura de falhas operacionais na interface Streamlit."""

import logging

import streamlit as st

_LOG = logging.getLogger(__name__)


def informar_falha(acao: str) -> None:
    """Não incluir na mensagem ou no log o SQL e os dados da ficha."""
    _LOG.error("Falha ao %s", acao)
    st.error(f"Não foi possível {acao}. Confira o histórico antes de repetir a operação.")
