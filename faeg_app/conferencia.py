"""Regras comuns da prévia e da gravação nas etapas operacionais."""
from decimal import Decimal

from database.models import Cliente, Local, Viagem
from database.saidas_operacionais import consultar_saidas, resumo_saidas
from faeg_app import agenda, coleta, peso, rotas
from faeg_app.recebimentos import centavos, moeda


def erro_previsao(form):
    contrato, adiant, saldo = (centavos(form.get(k)) for k in (
        "valor_negociado", "valor_adiant", "valor_saldo"))
    percentuais = [float(form.get(k) or 0) for k in ("perc_adiant", "perc_saldo")]
    definida = adiant or saldo or any(percentuais) or form.get("data_adiant") or form.get("data_saldo")
    if min(contrato, adiant, saldo) < 0 or (definida and adiant + saldo != contrato):
        return (f"Previsão de {moeda(adiant + saldo)} para {moeda(contrato)} negociados. "
                "Ajuste o adiantamento e o saldo para fechar o valor em centavos.")
    if any(p < 0 or p > 100 for p in percentuais):
        return "Revise os percentuais previstos. Cada parcela deve ficar entre 0% e 100%."
    return ""


def avisos_frota(form, motorista, veiculo, outros=()):
    validade = (motorista or {}).get("cnh_validade")
    if validade and form.get("data_coleta") and validade < form["data_coleta"]:
        yield f"CNH com validade até {validade:%d/%m/%Y}, anterior à coleta. Confira a renovação."
    if not veiculo:
        return
    for campo, capacidade, unidade in (("peso_kg", "capacidade_carga_kg", "kg"),
                                       ("volume_m3", "capacidade_volume_m3", "m³")):
        limite = Decimal(str(veiculo.get(capacidade) or 0))
        if limite <= 0:
            continue
        atual = Decimal(str(form.get(campo) or 0))
        total = atual + sum(Decimal(str(v.get(campo) or 0)) for v in outros)
        for origem, valor in (("Frete", atual), ("Saída", total)):
            if valor > limite and (origem == "Frete" or valor != atual):
                carga = f"{valor:g} {unidade}".replace(".", ",")
                maximo = f"{limite:g} {unidade}".replace(".", ",")
                yield f"{origem} acima da capacidade de {veiculo['placa']} · {carga} para o limite de {maximo}."


def referencia(cliente, coleta_local, entrega_local):
    def local(item):
        return [item.id_local, item.nome_local, item.cidade, item.uf] if item else None
    return {"contratante": [cliente.id_cliente, cliente.razao_social] if cliente else None,
            "coleta": local(coleta_local), "entrega": local(entrega_local)}


def registrar_referencia(db, viagem, cliente):
    atual = referencia(db.get(Cliente, cliente), db.get(Local, viagem.id_local_coleta),
                       db.get(Local, viagem.id_local_entrega))
    original = viagem.referencia_cadastral or {}
    # Editar apenas o valor não deve apagar uma divergência anterior.
    viagem.referencia_cadastral = {
        k: original[k] if original.get(k) and valor and original[k][0] == valor[0] else valor
        for k, valor in atual.items()}


def diferencas(viagem, cliente, origem, destino):
    if not viagem.referencia_cadastral:
        return "Legado sem referência histórica. Confira os cadastros atuais e a rota salva."
    atual = referencia(cliente, origem, destino)
    divergencias = [k for k, valor in atual.items() if viagem.referencia_cadastral.get(k) != valor]
    return "Cadastro alterado desde a referência salva · " + ", ".join(divergencias) if divergencias else ""


def pendencias(form, saidas=None, outros=()):
    """Gerar ações por etapa, sem exigir recebimento para concluir."""
    if not form.get("data_op") and ("_data_op_salva" not in form or form["_data_op_salva"]):
        yield 1, "Informe a data da operação."
    if not form.get("mot_id") or not form.get("vei_id"):
        yield 1, "Selecione motorista e veículo."
    if form.get("tipo_viagem") == "Ciclo" and not (form.get("ciclo_nome") or "").strip():
        yield 1, "Informe o ciclo."
    if rotas.pendencias(form):
        yield 2, "Confira a origem e o destino da rota."
    if peso.conferir(form).pendente:
        yield 2, "Confira o peso da carga."
    if not form.get("cli_id"):
        yield 3, "Escolha o contratante."
    if erro := erro_previsao(form):
        yield 4, erro
    if not form.get("col_id") or not form.get("_aceite_coleta") or not coleta.valido(form.get("execucao_coleta")):
        yield 5, "Confirme a coleta e confira a execução."
    if not form.get("ent_id"):
        yield 6, "Selecione a entrega."
    for alerta in agenda.validar(form):
        if alerta.bloqueia:
            yield alerta.etapa, alerta.texto
    yield from pendencias_km(form, saidas, outros)


def pendencias_km(form, saidas, outros):
    if saidas:
        if not saidas["completo"]:
            yield 2, "Confira os odômetros incompletos ou sobrepostos das saídas."
        return
    intervalos = []
    for item in (form, *outros):
        ini, fim = item.get("odo_ini") or 0, item.get("odo_fin") or 0
        if not ini and not fim:
            continue
        if not ini or fim < ini:
            yield 2, "Corrija as leituras inicial e final do veículo."
            return
        if any(veiculo == item.get("vei_id") and max(a, ini) < min(b, fim)
               for veiculo, a, b in intervalos):
            yield 2, "Há odômetros sobrepostos no ciclo para o mesmo veículo."
            return
        intervalos.append((item.get("vei_id"), ini, fim))


def demais_leituras(db, ciclo_id, viagem_id):
    if not ciclo_id:
        return []
    return [{"vei_id": f.id_veiculo, "odo_ini": f.odometro_inicial, "odo_fin": f.odometro_final}
            for f in db.query(Viagem).filter_by(id_ciclo=ciclo_id)
            if f.id_viagem != viagem_id and f.status_viagem != "Cancelada"]


def conferir_fechamento(db, viagem, form):
    if viagem.status_viagem != "Concluída":
        return
    db.flush()
    saidas = consultar_saidas(db, viagem.id_ciclo)
    outros = demais_leituras(db, viagem.id_ciclo, viagem.id_viagem)
    for etapa, erro in pendencias_km(form, resumo_saidas(saidas) if saidas else None, outros):
        raise ValueError(f"Etapa {etapa} · {erro}")
