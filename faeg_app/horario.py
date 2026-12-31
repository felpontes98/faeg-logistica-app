"""Dia civil da operação FAEG. Instantes técnicos continuam em UTC."""
from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3), "Brasília")


def em_brasilia(instante):
    """As colunas técnicas sem informação de fuso são gravadas em UTC."""
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=timezone.utc)
    return instante.astimezone(BRASILIA)


def agora_local():
    return datetime.now(BRASILIA)


def hoje_local():
    return agora_local().date()
