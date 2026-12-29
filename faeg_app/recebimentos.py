"""Regras locais de recebimentos. Valores comparados em centavos inteiros."""
from decimal import Decimal, ROUND_HALF_UP
from unicodedata import normalize

from faeg_app.gravacao import Conflito

# Preserva o limite anterior do aceite e do fechamento até decisão da F07.
TOLERANCIA_CENTAVOS = 1


def centavos(valor):
    return int((Decimal(str(valor or 0)) * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def moeda(valor_centavos):
    return f"R$ {valor_centavos / 100:,.2f}".translate(str.maketrans(",.", ".,"))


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


def referencia_normalizada(texto):
    return "".join(normalize("NFKC", texto or "").split()).casefold()


def conflito_pagamento(anteriores, referencia, data, parcela, valor):
    ref = referencia_normalizada(referencia)
    for anterior in anteriores:
        ref_anterior = referencia_normalizada(_campo(anterior, "referencia"))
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


def parcelas_pix(itens, referencia):
    """Mesma revisão no formulário e na transação. Ignorar somente estornos."""
    chave = referencia_normalizada(referencia)
    if not chave:
        return ()
    return tuple(sorted((
        _campo(r, "id_recebimento"), _campo(r, "id_viagem"),
        _campo(r, "data_recebimento"), centavos(_campo(r, "valor_recebido")),
        centavos(_campo(r, "total_comprovante_pix")),
    ) for r in itens if not _campo(r, "cancelado")
                        and _campo(r, "forma_pagamento") == "Pix"
                        and referencia_normalizada(_campo(r, "referencia")) == chave))


def pix_sem_prova(itens, viagem, referencia, data, valor):
    """Uma coincidência sem ID pede conferência. Não é prova de duplicidade."""
    ref = referencia_normalizada(referencia)
    return tuple(sorted((
        _campo(r, "id_recebimento"), _campo(r, "id_viagem"),
    ) for r in itens if _campo(r, "id_viagem") != viagem and not _campo(r, "cancelado")
                        and _campo(r, "forma_pagamento") == "Pix"
                        and _campo(r, "data_recebimento") == data
                        and centavos(_campo(r, "valor_recebido")) == centavos(valor)
                        and (not ref or not referencia_normalizada(_campo(r, "referencia")))))


def _conferir_pix(db, frete, dados, total_pix, aceite_pix, distintos_pix):
    from database.models import RecebimentoFrete, Viagem
    valor = centavos(dados["valor_recebido"])
    ref = dados.get("referencia")
    if total_pix is not None and (dados.get("forma_pagamento") != "Pix" or not referencia_normalizada(ref)):
        raise Conflito("Para dividir um Pix, informe a referência da transação e a forma Pix.")
    if dados.get("forma_pagamento") != "Pix":
        return None
    # escrita() mantém a trava até o COMMIT inclusive ao disputar a primeira parcela.
    anteriores = db.query(RecebimentoFrete).filter_by(cancelado=False, forma_pagamento="Pix").all()
    duvidas = pix_sem_prova(anteriores, frete.id_viagem, ref,
                           dados["data_recebimento"], dados["valor_recebido"])
    if duvidas and (not referencia_normalizada(ref) or distintos_pix != duvidas):
        raise Conflito("Há Pix semelhante em outro frete sem referência suficiente para comparar. "
                       "Confira os comprovantes e informe o ID se for outro pagamento.")
    if not referencia_normalizada(ref):
        return None
    parcelas = parcelas_pix(anteriores, ref)
    declarado = centavos(total_pix) if total_pix is not None else valor
    if not valor <= declarado <= 999999999999:
        raise Conflito("O total do comprovante deve cobrir a parcela informada.")
    if parcelas:
        utilizado = sum(p[3] for p in parcelas)
        destinos = ", ".join(f"#{p[1]} ({moeda(p[3])})" for p in parcelas)
        # Um Pix antigo sem total declarado não pode ser ampliado por outra ficha.
        limite = parcelas[0][4]
        if not limite or any(p[4] != limite for p in parcelas) or utilizado + valor > limite:
            raise Conflito(f"Pix já registrado nos fretes {destinos}. "
                           f"Total usado {moeda(utilizado)}. Confira o comprovante antes de repetir.")
        if total_pix is None or declarado != limite:
            raise Conflito(f"Pix nos fretes {destinos}. Informe o total original de {moeda(limite)}.")
        if any(p[2] != dados["data_recebimento"] for p in parcelas):
            raise Conflito("A data de recebimento deve ser a mesma do Pix original.")
        def cliente(v):
            return v.financeiro_frete.id_cliente if v.financeiro_frete else v.ciclo.id_cliente
        if any(cliente(db.get(Viagem, p[1])) != cliente(frete) for p in parcelas):
            raise Conflito("A divisão de um Pix exige o mesmo contratante.")
    if (parcelas or declarado != valor) and aceite_pix != parcelas:
        raise Conflito("Confira as parcelas deste Pix e confirme a divisão antes de registrar.")
    return declarado / 100


def registrar(db, viagem, revisao, negociado, dados, *, distinto=False, excedente=False,
              ficha_aberta=None, total_pix=None, aceite_pix=None, contratante=None,
              distintos_pix=None):
    """Executar dentro de escrita(), com a leitura e a inclusão na mesma transação."""
    from database.models import RecebimentoFrete, Viagem
    from faeg_app.gravacao import conferir, versao_frete

    frete = db.get(Viagem, viagem, with_for_update=True)
    if frete is None:
        raise Conflito("O frete não está disponível. Confira a viagem.")
    if frete.status_viagem == "Cancelada":
        raise Conflito("Viagem cancelada. Novos recebimentos ficam bloqueados até a conferência do acerto.")
    if ficha_aberta is not None:
        conferir(ficha_aberta, versao_frete(frete), "O frete ou o ciclo")
    financeiro = frete.financeiro_frete
    if financeiro is None and len(frete.ciclo.viagens) == 1:
        financeiro = frete.ciclo.financeiro
    if not financeiro or centavos(financeiro.valor_negociado_total) != centavos(negociado):
        raise Conflito("A negociação difere da ficha salva. Confira e salve o frete antes de receber.")
    cliente = frete.financeiro_frete.id_cliente if frete.financeiro_frete else frete.ciclo.id_cliente
    if contratante is not None and contratante != cliente:
        raise Conflito("O contratante em edição difere do salvo. Confira a etapa 3 antes de receber.")
    ativos = db.query(RecebimentoFrete).filter_by(id_viagem=viagem, cancelado=False).all()
    ref = (dados.get("referencia") or "").strip()
    data, parcela = dados["data_recebimento"], dados["tipo_parcela"]
    valor = centavos(dados["valor_recebido"])
    if not data or valor <= 0:
        raise Conflito("Informe a data e o valor recebido antes de registrar.")
    if ref and not dados.get("id_conjunto"):
        conjuntos = db.query(RecebimentoFrete.referencia).filter(
            RecebimentoFrete.id_conjunto.isnot(None), RecebimentoFrete.cancelado.is_(False))
        if any(referencia_normalizada(r) == referencia_normalizada(ref) for (r,) in conjuntos):
            raise Conflito("Esta referência já pertence a um recebimento conjunto. Confira o histórico.")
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
    novo.total_comprovante_pix = _conferir_pix(db, frete, dados, total_pix, aceite_pix, distintos_pix)
    db.add(novo)
    db.flush()
    return novo.id_recebimento
