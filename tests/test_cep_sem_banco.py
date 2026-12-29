"""P05 com respostas inventadas, sem navegador, rede ou persistência."""
from copy import deepcopy
from unittest.mock import Mock

import pytest
from faeg_app import cep

NORTE = dict(cep="00000-031", logradouro="Rua Norte", bairro="Bairro de teste",
             localidade="Gama", uf="MG", complemento="NÃO COPIAR", numero="999")
SUL = dict(cep="00000-032", logradouro="Rua Sul", localidade="Zeta", uf="mg")
MANUAL = "Rua do Ensaio, 87, sala 4"


@pytest.mark.parametrize("entrada", ["00000031", "00000-031", " 00000-031 "])
def test_digitos_cache_e_mascara(entrada):
    ficha, local, cache = cep.Endereco(), cep.Endereco(), {}
    provedor = Mock(return_value=NORTE)
    ficha.consultar(entrada, provedor, cache)
    assert ficha.cep == "00000-031"
    assert ficha.valores == dict(endereco_completo="Rua Norte - Bairro de teste", cidade="Gama", uf="MG")
    ficha.consultar("00000-031", provedor, cache)
    ficha.editar("cidade", "Manual")
    local.consultar("00000031", provedor, cache)
    provedor.assert_called_once_with("00000031", timeout=3)
    assert local.valores["cidade"] == "Gama" and ficha.valores["cidade"] == "Manual"
    assert "complemento" not in cache["00000031"]
    assert "numero" not in cache["00000031"]
    cep.Endereco().consultar(entrada, provedor, {})
    assert provedor.call_count == 2


@pytest.mark.parametrize("entrada", ["", " ", "00000", "0000-0031", "00000 031", "00000.031",
                                    "00000-0310", "00000031x", "A0000031", "００００００３１"])
def test_vazio_ou_invalido_sem_consulta(entrada):
    ficha, provedor = cep.Endereco(), Mock()
    ficha.consultar(NORTE["cep"], Mock(return_value=NORTE), {})
    ficha.editar("endereco_completo", MANUAL)
    ficha.consultar(entrada, provedor, {})
    assert ficha.valores == dict(endereco_completo=MANUAL, cidade="", uf="")
    assert ficha.aviso == (cep.INVALIDO if entrada.strip() else "")
    assert not ficha.sugestoes
    provedor.assert_not_called()


@pytest.mark.parametrize("dados", [None, "erro", [], {}, {"cep": "00000031"}, SUL,
                                   dict(NORTE, cep=31), dict(NORTE, erro="x"), dict(NORTE, uf="ZZ"),
                                   dict(NORTE, logradouro=["rua"]), dict(NORTE, bairro="A\nB"),
                                   dict(NORTE, localidade="a"*101), dict(NORTE, logradouro="x"*250)])
def test_rejeita_retorno_sem_preencher_ou_guardar(dados):
    ficha, cache = cep.Endereco(dict(cidade="Minha")), {}
    ficha.consultar("00000031", Mock(return_value=dados), cache)
    assert ficha.aviso == cep.INCONSISTENTE
    assert not cache and not ficha.sugestoes
    assert ficha.valores == dict(endereco_completo="", cidade="Minha", uf="")


@pytest.mark.parametrize("falha,aviso", [
    ({"erro": "true"}, cep.AUSENTE), ({"erro": True}, cep.AUSENTE),
    (TimeoutError(), cep.DEMORA), (ConnectionError(), cep.INDISPONIVEL),
    (ValueError("resposta ilegível"), cep.INDISPONIVEL)])
def test_repetir_so_com_acao_explicita(falha, aviso):
    ficha, cache = cep.Endereco(dict(endereco_completo=MANUAL)), {}
    provedor = Mock(side_effect=[falha, NORTE])
    for _ in range(3):
        ficha.consultar("00000-031", provedor, cache)
    assert ficha.aviso == aviso and not cache and provedor.call_count == 1
    ficha.consultar("00000031", provedor, cache, repetir=True)
    assert not ficha.aviso and provedor.call_count == 2
    assert ficha.valores == dict(endereco_completo=MANUAL, cidade="Gama", uf="MG")
    assert ficha.sugestoes == {"endereco_completo": "Rua Norte - Bairro de teste"}


def test_atraso_mesmo_se_o_provedor_ignorar_o_limite(monkeypatch):
    ficha, cache = cep.Endereco(), {}
    monkeypatch.setattr(cep, "monotonic", Mock(side_effect=[10., 13.01]))
    ficha.consultar("00000-031", Mock(return_value=NORTE), cache)
    assert ficha.aviso == cep.DEMORA and not any(ficha.valores.values()) and not cache


def test_sem_provedor_permanece_manual():
    ficha = cep.Endereco(dict(cidade="Manual"))
    ficha.consultar("00000031", None, {})
    assert ficha.aviso == cep.INDISPONIVEL and ficha.valores["cidade"] == "Manual"


def test_troca_durante_consulta_e_edicao_manual():
    ficha, cache = cep.Endereco(), {}
    a = ficha.iniciar(NORTE["cep"])
    b = ficha.iniciar(SUL["cep"])
    ficha.editar("endereco_completo", MANUAL)
    ficha.editar("uf", "")
    assert ficha.concluir(b, SUL, cache)
    assert not ficha.concluir(a, NORTE, cache)
    assert not ficha.concluir(a, None, cache, cep.DEMORA)
    assert not ficha.aviso and set(cache) == {"00000032"}
    assert ficha.valores == dict(endereco_completo=MANUAL, cidade="Zeta", uf="")
    assert ficha.sugestoes == dict(endereco_completo="Rua Sul", uf="MG")


def test_mesmo_cep_apos_ida_e_volta_e_outra_ficha():
    ficha, outra, cache = cep.Endereco(), cep.Endereco(), {}
    a = ficha.iniciar("00000031")
    b = ficha.iniciar("00000032")
    c = ficha.iniciar("00000031")
    d = outra.iniciar("00000031")
    assert not ficha.concluir(a, NORTE, cache)
    assert not ficha.concluir(b, SUL, cache)
    assert not outra.concluir(c, NORTE, cache)
    assert not cache
    assert outra.concluir(d, NORTE, cache)
    assert ficha.concluir(c, NORTE, cache)
    assert not ficha.concluir(c, dict(NORTE, localidade="Errada"), cache)
    assert ficha.valores["cidade"] == "Gama"


def test_remover_cep_durante_consulta():
    ficha, cache = cep.Endereco(), {}
    a = ficha.iniciar("00000031")
    ficha.iniciar("")
    assert not ficha.concluir(a, NORTE, cache)
    assert not any(ficha.valores.values()) and not cache


def test_ficha_existente_nao_consulta_sozinha_nem_perde_valores():
    salva = dict(cep="00000031", endereco_completo=MANUAL, cidade="Gama", uf="MG")
    copia = deepcopy(salva)
    ficha, provedor = cep.Endereco(salva), Mock(return_value=SUL)
    ficha.consultar("00000-031", provedor, {})
    provedor.assert_not_called()
    ficha.consultar("00000-032", provedor, {})
    assert ficha.valores == dict(endereco_completo=MANUAL, cidade="Gama", uf="MG")
    assert ficha.sugestoes == dict(endereco_completo="Rua Sul", cidade="Zeta")
    assert salva == copia


def test_parcial_e_edicao_apagada():
    ficha, cache = cep.Endereco(), {}
    ficha.consultar("00000031", Mock(return_value=NORTE), cache)
    ficha.editar("cidade", "")
    ficha.consultar("00000051", Mock(return_value={"cep": "00000-051", "uf": "SP"}), cache)
    assert ficha.valores == dict(endereco_completo="", cidade="", uf="SP")
    ficha.consultar("00000031", None, cache)
    assert ficha.valores["cidade"] == "" and ficha.sugestoes == {"cidade": "Gama"}
    assert ficha.valores["uf"] == "MG"
