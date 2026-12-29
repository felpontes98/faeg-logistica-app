"""Regressão da etapa 2 com fichas independentes e referências fictícias."""
import json

import pytest

from faeg_app.saida_coleta import escolher, reconciliar


def ficha():
    return dict(vei_id=8, _escolha_saida="inicial", saida_coleta_ref="",
                cli_id=1, col_id=11, ent_id=32, execucao_coleta="terceiros",
                rota_origem="Ajustada/SP", rota_destino="Destino/MG")


@pytest.mark.parametrize("ref", ["p:provisoria", "s:7"])
def test_primeira_saida_e_adiamento_por_frete(ref):
    a, b = ficha(), ficha()
    assert reconciliar(a, {}, novo=True) == ""
    assert reconciliar(a, {ref:8}, novo=True) == ref
    assert a["saida_coleta_ref"] == ref
    escolher(a, "")
    a = json.loads(json.dumps(a))
    for opcoes in ({ref:8}, {}, {ref:8, "s:9":8}, {"s:9":8}):
        assert reconciliar(a, opcoes, novo=True) == ""
        assert a["saida_coleta_ref"] == ""
    assert reconciliar(b, {ref:8}, novo=True) == ref
    assert a == dict(ficha(), _escolha_saida="adiada")


@pytest.mark.parametrize("opcoes", [{}, {"s:7":7}, {"p:a":8,"p:b":8}, {"s:7":7,"p:b":8}])
def test_sem_automatismo_com_outra_placa_ou_quantidade(opcoes):
    assert reconciliar(ficha(), opcoes, novo=True) == ""


@pytest.mark.parametrize("novo", [True, False])
def test_escolha_independente_da_ordem_e_revisao_sem_substituir(novo):
    f = ficha()
    escolher(f, "s:7")
    for opcoes in ({"s:8":8, "s:7":8}, {"s:7":8, "s:8":8}, {"s:7":8}):
        assert reconciliar(f, opcoes, novo=novo) == "s:7"
    assert reconciliar(f, {"s:8":8}, novo=novo) == ""
    assert f == dict(ficha(), _escolha_saida="revisar")
    assert reconciliar(f, {"s:8":8}, novo=novo) == ""
    escolher(f, "s:8")
    assert reconciliar(f, {"s:8":8}, novo=novo) == "s:8"


def test_troca_de_veiculo_exige_revisao():
    f = ficha()
    assert reconciliar(f, {"p:a":8}, novo=True) == "p:a"
    f["vei_id"] = 7
    assert reconciliar(f, {"p:a":8}, novo=True) == ""
    assert reconciliar(f, {"p:b":7}, novo=True) == ""
    assert f["_escolha_saida"] == "revisar"


def test_frete_salvo_ou_rascunho_antigo_vazio_nao_ganha_saida():
    f = ficha()
    assert reconciliar(f, {"s:7":8}, novo=False) == ""
    del f["_escolha_saida"]
    assert reconciliar(f, {"s:7":8}, novo=True) == ""
    f["saida_coleta_ref"] = "s:7"
    assert reconciliar(f, {"s:7":8}, novo=False) == "s:7"
