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


def chave_aceite(estado, prefixo, negociado, recebido, valor, *detalhes):
    proposta = prefixo, centavos(negociado), centavos(recebido), centavos(valor), detalhes
    if estado.get("_rec_proposta") != proposta:
        estado["_rec_proposta"] = proposta
        estado["_rec_revisao"] = estado.get("_rec_revisao", 0) + 1
    return f"{prefixo}confirmar_excedente_{estado['_rec_revisao']}"


def conflito_pagamento(anteriores, referencia, data, parcela, valor):
    ref = referencia.strip().casefold()
    for anterior in anteriores:
        ref_anterior = (_campo(anterior, "referencia") or "").strip().casefold()
        if ref and ref == ref_anterior:
            return True
        if (not ref and not ref_anterior and _campo(anterior, "data_recebimento") == data
                and _campo(anterior, "tipo_parcela") == parcela
                and centavos(_campo(anterior, "valor_recebido")) == centavos(valor)):
            return True
    return False


def _campo(item, nome):
    return item[nome] if isinstance(item, dict) else getattr(item, nome)


def assinatura(ativos):
    # Um cancelamento e nova entrada de mesmo valor não mantêm a mesma revisão.
    return tuple(sorted((
        _campo(r, "id_recebimento"), centavos(_campo(r, "valor_recebido")),
        _campo(r, "data_recebimento"), _campo(r, "tipo_parcela"),
        _campo(r, "referencia"), _campo(r, "forma_pagamento"),
    ) for r in ativos))


def sem_prova(ativos, ref, data, parcela, valor):
    return any((not ref.strip() or not (_campo(r, "referencia") or "").strip())
               and _campo(r, "data_recebimento") == data
               and _campo(r, "tipo_parcela") == parcela
               and centavos(_campo(r, "valor_recebido")) == centavos(valor)
               for r in ativos)


def registrar(db, viagem, revisao, negociado, dados, *, distinto=False, excedente=False,
              ficha_aberta=None):
    """Executar dentro de escrita(), com a leitura e a inclusão na mesma transação."""
    from database.models import RecebimentoFrete, Viagem
    from faeg_app.gravacao import Conflito, conferir, versao_frete

    frete = db.get(Viagem, viagem, with_for_update=True)
    if frete is None:
        raise Conflito("O frete não está disponível. Confira a viagem.")
    if ficha_aberta is not None:
        conferir(ficha_aberta, versao_frete(frete), "O frete ou o ciclo")
    financeiro = frete.financeiro_frete
    if financeiro is None and len(frete.ciclo.viagens) == 1:
        financeiro = frete.ciclo.financeiro
    if not financeiro or centavos(financeiro.valor_negociado_total) != centavos(negociado):
        raise Conflito("A negociação difere da ficha salva. Confira e salve o frete antes de receber.")
    ativos = db.query(RecebimentoFrete).filter_by(id_viagem=viagem, cancelado=False).all()
    ref = (dados.get("referencia") or "").strip()
    data, parcela = dados["data_recebimento"], dados["tipo_parcela"]
    valor = centavos(dados["valor_recebido"])
    if not data or valor <= 0:
        raise Conflito("Informe a data e o valor recebido antes de registrar.")
    if conflito_pagamento(ativos, ref, data, parcela, valor / 100):
        raise Conflito("Possível pagamento já registrado. Confira o histórico e o comprovante.")
    if assinatura(ativos) != revisao:
        raise Conflito("Os recebimentos mudaram. Confira o novo saldo antes de enviar novamente.")
    if sem_prova(ativos, ref, data, parcela, valor / 100) and not (ref and distinto):
        raise Conflito("Pagamento semelhante sem referência. Confira o histórico. Se for outra "
                       "transação, informe uma referência distinta e confirme os comprovantes.")
    total = sum(centavos(r.valor_recebido) for r in ativos)
    if total + valor - centavos(negociado) > TOLERANCIA_CENTAVOS and not excedente:
        raise Conflito("Confirme o valor acima do negociado antes de registrar.")
    novo = RecebimentoFrete(id_viagem=viagem, **dados)
    novo.referencia = ref or None
    db.add(novo)
    db.flush()
    return novo.id_recebimento
