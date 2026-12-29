"""P03 e A06 com fichas fictícias e listas. Sem importação da camada de banco."""
from copy import deepcopy
from decimal import Decimal
import json

import pytest
from faeg_app import peso
from faeg_app.filtros import FiltrosPainel, rotulo_cliente, situacao_financeira


def ficha(qtd=6, entrada=180, base=peso.UNITARIO, anterior=180):
    return dict(qt_volumes=qtd, peso_informado_kg=entrada, peso_base=base, peso_kg=anterior)


@pytest.mark.parametrize("base,quantidade,entrada,esperado", [
    (peso.TOTAL, 6, 180, "180.00"),
    (peso.TOTAL, 0, 123.45, "123.45"),
    (peso.TOTAL, 2, 1.235, "1.24"),
    (peso.TOTAL, 99, 0, "0.00"),
    (peso.UNITARIO, 6, 180, "1080.00"),
    (peso.UNITARIO, 6, 0.125, "0.75"),
    (peso.UNITARIO, 3, 1.115, "3.35"),
    (peso.UNITARIO, 1, 9999999999.99, "9999999999.99"),
])
def test_total_so_muda_apos_aceite(base, quantidade, entrada, esperado):
    form = ficha(quantidade, entrada, base, 100.)
    c = peso.conferir(form)
    assert c.pendente and c.total == Decimal(esperado) and form["peso_kg"] == 100.
    assert peso.confirmar(form, c.assinatura)
    assert form["peso_kg"] == float(esperado) and form["peso_informado_kg"] == entrada
    assert not peso.conferir(json.loads(json.dumps(form))).pendente
    assert not peso.confirmar(form, c.assinatura)


@pytest.mark.parametrize("quantidade", [0, -1, 1.5, None, False, "6", 2147483648])
def test_volume_invalido(quantidade):
    form = ficha(quantidade)
    c = peso.conferir(form)
    assert c.pendente and not peso.confirmar(form, c.assinatura) and form["peso_kg"] == 180


@pytest.mark.parametrize("valor", [None, "abc", -5, 0, float("nan"), float("inf"), 1.0001, 9999999999.99])
def test_valor_invalido_ou_total_fora_da_faixa(valor):
    form = ficha(6, valor)
    assert peso.conferir(form).pendente and peso.conferir(form).total is None


@pytest.mark.parametrize("base", [None, "", "Quilo", "Total presumido"])
def test_sem_base_nao_extrai_peso_do_texto(base):
    form = dict(ficha(base=base), tipo_material="180 kg por caixa")
    assert peso.conferir(form).pendente and form["peso_kg"] == 180


@pytest.mark.parametrize("campo,novo", [
    ("qt_volumes", 7), ("peso_informado_kg", 185.), ("peso_kg", 190.), ("peso_base", peso.TOTAL)
])
def test_rejeita_confirmacao_desatualizada(campo, novo):
    form = ficha()
    c = peso.conferir(form)
    form[campo] = novo
    antes = deepcopy(form)
    assert not peso.confirmar(form, c.assinatura)
    assert form == antes


@pytest.mark.parametrize("anterior", [None, 0, 180, 1080])
def test_historico_e_peso_opcional(anterior):
    form = dict(peso_kg=anterior, qt_volumes=6)
    assert not peso.conferir(form).pendente
    peso.restaurar(form)
    assert not peso.conferir(form).pendente and form["peso_kg"] == anterior
    assert form["peso_base"] == (peso.TOTAL if anterior else None)


def test_aceite_de_novo_total_apos_quantidade_ou_correcao():
    form = ficha()
    assert peso.confirmar(form, peso.conferir(form).assinatura)
    form["qt_volumes"] = 2
    assert peso.conferir(form).pendente and peso.conferir(form).total == 360
    peso.restaurar(form)
    form["qt_volumes"] = 8
    assert form["peso_kg"] == 1080 and not peso.conferir(form).pendente


VIAGENS = [
    dict(codigo_viagem="V1", cliente="Alfa", status="Entregue", tipo_viagem="Individual", financeiro="Quitado"),
    dict(codigo_viagem="V2", cliente="Alfa", status="Planejada", tipo_viagem="Ciclo", financeiro="Parcial"),
    dict(codigo_viagem="V3", cliente="Beta", status="Entregue", tipo_viagem="Ciclo", financeiro=None),
    dict(codigo_viagem="V4", cliente="Todos", status="Planejada", tipo_viagem="Individual"),
]
DESPESAS = [{"Código Viagem": v["codigo_viagem"], "Situação": "Ativa"} for v in VIAGENS]
DESPESAS += [{"Código Viagem": "V1", "Situação": "Cancelada"}, {"Código Viagem": "V5"}, {}]


@pytest.mark.parametrize("campos,selecionados", [
    ({}, ["V1", "V2", "V3", "V4"]),
    ({"operacao": "Entregue"}, ["V1", "V3"]),
    ({"financeiro": "Quitado"}, ["V1"]),
    ({"financeiro": "Parcial"}, ["V2"]),
    ({"financeiro": "Sem recebimento"}, ["V3", "V4"]),
    ({"tipo": "Ciclo"}, ["V2", "V3"]),
    ({"cliente": "Alfa"}, ["V1", "V2"]),
    ({"cliente": "Todos"}, ["V4"]),
    ({"cliente": "Novo"}, []),
    ({"operacao": "Entregue", "financeiro": "Parcial"}, []),
    ({"cliente": "Alfa", "tipo": "Ciclo", "operacao": "Planejada", "financeiro": "Parcial"}, ["V2"]),
])
def test_painel_e_despesas_usam_a_mesma_selecao(campos, selecionados):
    viagens, despesas = deepcopy(VIAGENS), deepcopy(DESPESAS)
    filtro = FiltrosPainel(**campos)
    v, d = filtro.selecionar(viagens, despesas)
    assert [x["codigo_viagem"] for x in v] == [x["Código Viagem"] for x in d] == selecionados
    assert all(valor in filtro.descricao for valor in campos.values())
    assert viagens == VIAGENS and despesas == DESPESAS


def test_rotulos_financeiros_e_cliente_todos():
    assert rotulo_cliente(None) != rotulo_cliente("Todos")
    assert situacao_financeira({}) == situacao_financeira({"financeiro": None}) == "Sem recebimento"
    assert FiltrosPainel(cliente="Empresa\nTeste").descricao.endswith("Cliente: Empresa Teste")


@pytest.mark.parametrize("situacao", ["Pagamento Quitado", "Recebimento Parcial",
                                      "Recebimento a Conferir", "Conferir legado"])
def test_rotulos_do_fluxo_de_fretes(situacao):
    original = dict(VIAGENS[0], financeiro=situacao)
    filtro = FiltrosPainel(financeiro=situacao)
    assert filtro.selecionar([original, VIAGENS[1]], [])[0] == [original]
    assert f"Financeiro: {situacao}" in filtro.descricao
