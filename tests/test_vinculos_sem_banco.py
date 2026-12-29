"""Exercita a ficha serializável sem importar Streamlit, sessão ou modelos."""
from copy import deepcopy
from itertools import permutations
import json

import pytest

from faeg_app import vinculos as v


def local(n, cliente=1):
    return dict(id_local=n, id_cliente=cliente, cidade="Alfa", uf="SP", endereco_completo=f"Rua {n}")


def dados():
    locais = {11: local(11), 32: local(32, 3)}
    return {"mot_id": {9}, "vei_id": {8}, "cli_id": {1, 2, 3}, "col_id": locais, "ent_id": locais}


def ficha():
    f = dict(mot_id=9, vei_id=8, cli_id=1, ent_id=32, col_id=0, rota_destino="Manual/MG")
    v.revalidar(f, dados())
    return f


@pytest.mark.parametrize("remover", [(k,) for k in v.CAMPOS] + [tuple(v.CAMPOS)])
def test_a01_revalidacao_individual_e_conjunta(remover):
    f = ficha()
    v.registrar_coleta(f, local(11))
    f["rota_origem"] = "Digitado/SP"
    d = dados()
    for k in remover:
        d[k] = {}
    v.revalidar(f, d)
    for campo in remover:
        assert f[campo] == 0 and f["_revisar"][campo]
    assert (f["rota_origem"], f["rota_destino"]) == ("Digitado/SP", "Manual/MG")
    assert v.revalidar(f, dados())  # A reaparição não autoriza a retomada silenciosa.


@pytest.mark.parametrize("ordem", list(permutations([11, 31, 32])))
def test_t06_ordem_dos_locais(ordem):
    f = ficha()
    lista = [local(i) for i in ordem]
    assert v.proposta(f, lista) is None and not f["col_id"] and not f.get("rota_origem")
    assert v.escolher(f, lista, f["_contexto_coleta"], v.versao(local(31)))
    assert (f["col_id"], f["rota_origem"], f["ent_id"]) == (31, "Alfa/SP", 32)


@pytest.mark.parametrize("mudanca", ["endereco", "segundo", "removido", "cliente", "retomada", "frete"])
def test_t12_aceite_antigo(mudanca):
    f = ficha()
    lista = [local(11)]
    contexto, _, registro = v.proposta(f, lista)
    if mudanca == "endereco":
        lista[0]["cep"] = "00000-001"
    if mudanca == "segundo":
        lista.append(local(21))
    if mudanca == "removido":
        lista.clear()
    if mudanca == "cliente":
        v.trocar_cliente(f, 2)
        v.trocar_cliente(f, 1)
    if mudanca == "retomada":
        v.renovar_contexto(f)
    if mudanca == "frete":
        f = ficha()
    assert not v.escolher(f, lista, contexto, registro, unica=True)
    assert f["col_id"] == 0 and not f.get("rota_origem")


def test_t12_duplo_clique_e_retomada():
    f = ficha()
    lista = [local(11)]
    contexto, _, registro = v.proposta(f, lista)
    assert v.escolher(f, lista, contexto, registro, unica=True)
    copia = deepcopy(f)
    assert not v.escolher(f, lista, contexto, registro, unica=True)
    assert f == copia and not v.revalidar(json.loads(json.dumps(f)), dados())
    d = dados()
    d["col_id"][21] = local(21)
    assert v.revalidar(f, d) == ["col_id"]


def test_aceite_ausente_no_rascunho_legado_e_viagem_salva():
    f = ficha()
    f.update(col_id=11, rota_origem="Histórico/SP")
    assert v.revalidar(f, dados()) == ["col_id"]
    v.registrar_coleta(f, local(11), salva=True)
    assert not v.revalidar(f, dados())
    assert f["rota_origem"] == "Histórico/SP"


@pytest.mark.parametrize("manual", [None, "", "Vila/SP", "Alfa/SP"])
def test_t07_proteger_valores_manuais(manual):
    f = ficha()
    v.registrar_coleta(f, local(11))
    if manual is not None:
        f.update(rota_origem=manual, _origem_manual=True)
        f.pop("_origem_automatica", None)
    v.trocar_cliente(f, 0)
    v.trocar_cliente(f, 2)
    assert f["col_id"] == 0 and f["_revisar"]["col_id"] == 11
    assert not v.proposta(f, [local(11)])
    independente = local(21, None)
    v.escolher(f, [independente], f["_contexto_coleta"], v.versao(independente))
    assert f["rota_origem"] == ("Alfa/SP" if manual is None else manual)
    assert (f["cli_id"], f["col_id"], f["ent_id"], f["rota_destino"]) == (2, 21, 32, "Manual/MG")
