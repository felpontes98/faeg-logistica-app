"""P04. A decisão é do operador e pertence a um só frete."""
from copy import deepcopy
import json

import pytest

from faeg_app import coleta, rotas, vinculos


def local(ident=11, empresa=1, cidade="Alfa"):
    return dict(id_local=ident, id_cliente=empresa, cidade=cidade, uf="SP")


def ficha():
    form = dict(cli_id=1, mot_id=9, vei_id=8, ent_id=41, id_frete="FV_TESTE",
                rota_destino="Lume/RJ", valor_negociado=1500, saida_coleta_ref="s:7")
    vinculos.registrar_coleta(form, local())
    return form


@pytest.mark.parametrize("tipo", [None, "propria", "terceiros"])
@pytest.mark.parametrize("condutor", [None, "Frota Própria (CLT)", "Agregado", "Terceiro (TAC)", "Outros"])
def test_sem_inferencia_nem_alteracao_em_outros_campos(tipo, condutor):
    form = ficha()
    assert form.get("execucao_coleta") is None
    antes = deepcopy(form)
    assert coleta.escolher(form, coleta.revisao(form), tipo)
    for empresa in (1, None, 3):
        coleta.relacao_local(1, local(empresa=empresa), {1: {}, 3: {}})
        assert coleta.vinculo({"vinculo": condutor}) == (condutor or "")
        assert form["execucao_coleta"] == tipo
    assert {k: form[k] for k in antes} == antes
    assert vinculos.aceite_valido(form, {11: local()})


@pytest.mark.parametrize("tipo,rotulo", [(None, "A definir"), ("propria", "Coleta própria"),
                                        ("terceiros", "Coleta de terceiros")])
def test_rotulo_e_json(tipo, rotulo):
    form = ficha()
    assert coleta.escolher(form, coleta.revisao(form), tipo)
    assert coleta.rotulo(json.loads(json.dumps(form))["execucao_coleta"]) == rotulo


@pytest.mark.parametrize("tipo", ["", "CLT", "Agregado", "Terceiro (TAC)", "PROPRIA", False, 0, [], {}])
def test_rejeitar_valor_inesperado(tipo):
    form = ficha()
    assert coleta.escolher(form, coleta.revisao(form), "terceiros")
    antes = deepcopy(form)
    assert not coleta.escolher(form, coleta.revisao(form), tipo)
    assert form == antes and not coleta.valido(tipo)
    assert coleta.rotulo(tipo) == "Revisar na etapa 5"


def test_trocas_de_local_e_contratante_mantem_escolha_e_edicao():
    form = ficha()
    rotas.editar(form, rotas.ORIGEM, "Manual/SP")
    assert coleta.escolher(form, coleta.revisao(form), "propria")
    vinculos.trocar_cliente(form, 2)
    assert form["col_id"] == 0 and form["execucao_coleta"] == "propria"
    vinculos.registrar_coleta(form, local(22, 3, "Beta"))
    assert form["rota_origem"] == "Manual/SP" and form["execucao_coleta"] == "propria"
    assert form["cli_id"] == 2 and form["ent_id"] == 41
    vinculos.retirar_coleta(form, revisar=False)
    assert form["col_id"] == 0 and form["execucao_coleta"] == "propria"


def test_dois_fretes_mesma_saida_e_repeticao_atrasada():
    a, b = ficha(), ficha()
    b.update(id_frete="FV_B")
    token = coleta.revisao(a)
    assert coleta.escolher(a, token, "terceiros")
    assert not coleta.escolher(b, token, "propria")
    assert not coleta.escolher(a, token, "propria")
    assert not coleta.escolher(b, None, "propria")
    assert b.get("execucao_coleta") is None
    assert coleta.escolher(b, coleta.revisao(b), "propria")
    assert a["execucao_coleta"] == "terceiros" and b["execucao_coleta"] == "propria"
    assert coleta.escolher(a, coleta.revisao(a), None)
    assert a["execucao_coleta"] is None and b["execucao_coleta"] == "propria"


@pytest.mark.parametrize("cliente,ponto,esperado", [
    (1, None, "ainda não selecionado"), (0, local(), "Contratante ainda"),
    (1, local(), "ao contratante"), (2, local(), "outra empresa"),
    (1, local(21, None), "independente"), (1, local(22, 9), "indisponível")])
def test_relacao_descritiva(cliente, ponto, esperado):
    assert esperado in coleta.relacao_local(cliente, ponto, {1: {}, 2: {}})
