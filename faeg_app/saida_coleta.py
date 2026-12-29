"""Decisão de vínculo físico da etapa 2, independente do local e da execução da coleta."""


def escolher(form, referencia):
    """Registrar a intenção no frete, inclusive quando o operador esvazia o seletor."""
    form["saida_coleta_ref"] = referencia or ""
    form["_escolha_saida"] = "manual" if referencia else "adiada"


def reconciliar(form, veiculos_por_saida, *, novo):
    """Usar somente as referências da operação atual, sem depender da ordem da lista."""
    ref = form.get("saida_coleta_ref") or ""
    veiculo = form.get("vei_id")
    if ref:
        if not veiculo or veiculos_por_saida.get(ref) != veiculo:
            # A saída desapareceu ou o veículo mudou. Outra saída exige nova escolha.
            form["_escolha_saida"] = "revisar"
            ref = ""
    elif novo and form.get("_escolha_saida") == "inicial" and len(veiculos_por_saida) == 1:
        unica, placa_id = next(iter(veiculos_por_saida.items()))
        if veiculo and placa_id == veiculo:
            ref = unica
            form["_escolha_saida"] = "automatica"
    # Em rascunhos antigos, um valor vazio sem marcador pode ser um adiamento.
    form["saida_coleta_ref"] = ref
    return ref
