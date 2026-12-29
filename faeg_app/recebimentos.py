"""Regras locais de recebimentos. Valores comparados em centavos inteiros."""
from decimal import Decimal, ROUND_HALF_UP

# Preserva o limite anterior do aceite e do fechamento até decisão da F07.
TOLERANCIA_CENTAVOS = 1


def centavos(valor):
    return int((Decimal(str(valor or 0)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def excede(negociado, recebido, novo=0):
    return centavos(recebido) + centavos(novo) - centavos(negociado) > TOLERANCIA_CENTAVOS


def preparar_formulario(estado, viagem):
    """A troca, inclusive A → B → A, não deve reaproveitar controles do frete anterior."""
    if estado.get("_rec_ativo") != viagem:
        estado["_rec_ativo"] = viagem
        estado["_rec_versao"] = estado.get("_rec_versao", 0) + 1
        estado.pop("_rec_proposta", None)
    return f"rec_{viagem}_{estado['_rec_versao']}_"


def chave_aceite(estado, prefixo, negociado, recebido, valor):
    proposta = prefixo, centavos(negociado), centavos(recebido), centavos(valor)
    if estado.get("_rec_proposta") != proposta:
        estado["_rec_proposta"] = proposta
        estado["_rec_revisao"] = estado.get("_rec_revisao", 0) + 1
    return f"{prefixo}confirmar_excedente_{estado['_rec_revisao']}"


def conflito_pagamento(anteriores, referencia, data, parcela, valor):
    ref = referencia.strip().casefold()
    for anterior in anteriores:
        ref_anterior = (anterior.referencia or "").strip().casefold()
        if ref and ref == ref_anterior:
            return True
        if (not ref and not ref_anterior and anterior.data_recebimento == data
                and anterior.tipo_parcela == parcela and centavos(anterior.valor_recebido) == centavos(valor)):
            return True
    return False
