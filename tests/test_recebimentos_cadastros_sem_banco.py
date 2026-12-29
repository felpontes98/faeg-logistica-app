"""A04 e A07 · apenas estruturas de Python e substitutos em memória, sem conexão."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from datetime import date
from decimal import Decimal
from threading import Barrier
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from faeg_app.cadastros import cadastro_conferido, comparar_como, conferir, RevisarCadastro
from faeg_app.recebimentos import (
    centavos, chave_aceite, conflito_pagamento, excede, preparar_formulario,
)


@pytest.mark.parametrize("valor,esperado", [(1000, False), (1000.01, False), (1000.02, True),
                                             (999.99, False), (Decimal("1000.015"), True)])
def test_limite_em_centavos(valor, esperado):
    assert excede(1000., valor) == excede(1000., 0, valor) == esperado


def test_soma_fracionaria():
    assert not excede(0.28, 0.1, 0.19)
    assert excede(0.28, 0.1, 0.2)
    assert centavos(.1 + .2) == 30


def test_retorno_ao_frete_anterior_nao_recupera_aceite():
    estado = {}
    prefixos = [preparar_formulario(estado, n) for n in [101, 101, 102, 101, 0, 101]]
    assert prefixos[0] == prefixos[1]
    assert len(set(prefixos)) == 5


@pytest.mark.parametrize("indice", range(3))
def test_mudar_qualquer_valor_financeiro_exige_nova_confirmacao(indice):
    estado = {}
    valores = [1000, 100, 950]
    original = chave_aceite(estado, "rec_101_1_", *valores)
    assert chave_aceite(estado, "rec_101_1_", *valores) == original
    valores[indice] += .01
    outra = chave_aceite(estado, "rec_101_1_", *valores)
    volta = chave_aceite(estado, "rec_101_1_", 1000, 100, 950)
    assert len({original, outra, volta}) == 3


@pytest.mark.parametrize("anterior,ref,dia,parcela,valor,repetido", [
    ("PIX-FICTICIO", " pix-ficticio ", 15, "Saldo", 10, True),
    ("PIX-FICTICIO", "PIX-FICTICIO-2", 14, "Saldo", 50, False),
    ("", "", 14, "Saldo", 50, True),
    ("", "NOVA", 14, "Saldo", 50, False),
    ("", "", 14, "Saldo", 50.01, False),
    ("", "", 15, "Saldo", 50, False),
    ("", "", 14, "Adiantamento", 50, False),
])
def test_pagamento_legitimo_e_repetido(anterior, ref, dia, parcela, valor, repetido):
    p = SimpleNamespace(referencia=anterior, data_recebimento=date(2027, 1, 14),
                        tipo_parcela="Saldo", valor_recebido=Decimal("50"))
    assert conflito_pagamento([p], ref, date(2027, 1, dia), parcela, valor) == repetido


@pytest.mark.parametrize("a,b", [("FIC-0007", " fic 0007 "), ("FIC0A99", "fic-0a99"),
                                 ("00.000.000/0000-00", "00000000000000"),
                                 ("12.ABC.000/0000-00", "12abc000000000"),
                                 ("０００.０００.０００-００", "00000000000")])
def test_mascaras(a, b):
    assert comparar_como(a) == comparar_como(b)


@pytest.mark.parametrize("a,b", [("0001", "1"), ("ABC0123", "ABC0124"), ("1A", "1B"), ("O", "0")])
def test_preserva_diferencas_reais(a, b):
    assert comparar_como(a) != comparar_como(b)


@pytest.mark.parametrize("tipo,campos,existente,ficha", [
    ("Cliente", dict(cnpj_cpf="00000000000000"), dict(cnpj_cpf="00.000.000/0000-00"), "id_cliente"),
    ("Motorista", dict(cpf="00000000000", cnh_numero="00000000009"), dict(cpf="000.000.000-00"), "id_motorista"),
    ("Motorista", dict(cpf="12345678901", cnh_numero="00000000009"), dict(cnh_numero="000000000-09"), "id_motorista"),
    ("Veiculo", dict(placa="fic0007", renavam=""), dict(placa="FIC-0007"), "id_veiculo"),
    ("Veiculo", dict(placa="fic0008", renavam="00000000009"), dict(renavam="000000000-09"), "id_veiculo"),
    ("Fornecedor", dict(cnpj="00000000000000"), dict(cnpj="00.000.000/0000-00"), "id_fornecedor"),
])
def test_inclusao_e_edicao(tipo, campos, existente, ficha):
    lista = [{ficha: 7, **existente}, {ficha: 8}]
    conferir(tipo, 7, campos, lista)
    for id_alvo in (None, 8):
        with pytest.raises(RevisarCadastro, match="nº 7"):
            conferir(tipo, id_alvo, campos, lista)


@pytest.mark.parametrize("campo", ["", " ", "--", "   /  ", "..."])
def test_mascara_sozinha_nao_e_identificador(campo):
    with pytest.raises(RevisarCadastro):
        conferir("Cliente", None, dict(cnpj_cpf=campo), [])


def test_opcionais_ausentes():
    conferir("Veiculo", None, dict(placa="FIC0099", renavam=""), [dict(renavam=None)])
    conferir("Fornecedor", None, dict(cnpj=""), [dict(cnpj=None)])


class Veiculo:
    id_veiculo, descricao_marca, placa, renavam = "id_veiculo", "descricao_marca", "placa", "renavam"


def test_colisao_visivel_interrompe_antes_de_criar_sessao():
    abrir = Mock(side_effect=AssertionError("Não deveria abrir"))
    with pytest.raises(RevisarCadastro, match="Placa"):
        with cadastro_conferido(abrir, Veiculo, [dict(id_veiculo=7, placa="FIC-0007")],
                                None, placa="fic0007", renavam=None):
            pytest.fail("Duplicidade não detectada")
    abrir.assert_not_called()


def test_colisao_surgiu_apos_carregar_lista():
    sessao = Mock()
    sessao.query.return_value.all.return_value = [SimpleNamespace(id_veiculo=8, placa="FIC-0007")]
    with pytest.raises(RevisarCadastro, match="nº 8"):
        with cadastro_conferido(lambda: nullcontext(sessao), Veiculo, [],
                                None, placa="fic0007", renavam=""):
            pytest.fail("A lista estava desatualizada")
    sessao.commit.assert_not_called()


def test_removido_antes_de_editar():
    sessao = Mock()
    sessao.query.return_value.all.return_value = []
    with pytest.raises(RevisarCadastro, match="não está disponível"):
        with cadastro_conferido(lambda: nullcontext(sessao), Veiculo, [dict(id_veiculo=7)],
                                7, placa="fic0007", renavam=""):
            pytest.fail("A edição não pode virar inclusão")


def test_duas_sessoes_ficticias_do_mesmo_processo():
    inicio, compartilhados = Barrier(2), []

    def tentar(placa):
        sessao = Mock()
        sessao.query.return_value.all.side_effect = lambda: list(compartilhados)
        inicio.wait(timeout=5)
        try:
            with cadastro_conferido(lambda: nullcontext(sessao), Veiculo, [], None,
                                    placa=placa, renavam=""):
                compartilhados.append(dict(id_veiculo=7, placa=placa))
                return "aceito"
        except RevisarCadastro:
            return "bloqueado"

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(tentar, ("fic0007", "FIC-0007"))) == ["aceito", "bloqueado"]
    assert len(compartilhados) == 1
