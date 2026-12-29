"""Formatação v1.1.0. Exemplos fictícios, sem rede."""
from decimal import Decimal
import json
from pathlib import Path
import shutil
import subprocess

import pandas as pd
import pytest

from faeg_app import formatacao as fmt
from faeg_app.cadastros import comparar_como


CASOS = [
    ("Telefone", "11900000000", "(11) 90000-0000"),
    ("Telefone", "1130000000", "(11) 3000-0000"),
    ("Telefone / WhatsApp", "+5511900000000", "+55 (11) 90000-0000"),
    ("Telefone", "551130000000", "+55 (11) 3000-0000"),
    ("Telefone", "55900000000", "(55) 90000-0000"),
    ("Telefone", "+12025550123", "+12025550123"),
    ("Telefone", "119000", "119000"),
    ("Telefone", "", ""),
    ("Contato / Portaria", "Ana, ramal 004", "Ana, ramal 004"),
    ("Contato / Portaria", "1130000000 r. 12", "1130000000 r. 12"),
    ("Contato / Portaria", "1130000000", "(11) 3000-0000"),
    ("CPF *", "00100200304", "001.002.003-04"),
    ("CPF *", "teste-9", "teste-9"),
    ("CPF *", "00123456000190", "00123456000190"),
    ("CNPJ / CPF *", "00100200304", "001.002.003-04"),
    ("CNPJ / CPF *", "00123456000190", "00.123.456/0001-90"),
    ("CNPJ / CPF *", "12abc345000190", "12.ABC.345/0001-90"),
    ("CNPJ", "12.abC.345/0001-90", "12.ABC.345/0001-90"),
    ("CNPJ", "00100200304", "00100200304"),
    ("CNPJ", "12abc34500019x", "12abc34500019x"),
    ("Placa *", "abc1234", "ABC-1234"),
    ("Placa *", "abc-1d23", "ABC1D23"),
    ("Placa *", "abc12", "abc12"),
    ("CEP", "00000039", "00000-039"),
    ("CEP", "0001", "0001"),
]


@pytest.mark.parametrize("campo,entrada,esperado", CASOS)
def test_mascara_idempotente(campo, entrada, esperado):
    funcao, *args = {
        "Telefone": (fmt.telefone,), "Telefone / WhatsApp": (fmt.telefone,),
        "Contato / Portaria": (fmt.telefone,), "CPF *": (fmt.documento, "cpf"),
        "CNPJ / CPF *": (fmt.documento,), "CNPJ": (fmt.documento, "cnpj"),
        "Placa *": (fmt.placa,), "CEP": (fmt.cep,),
    }[campo]
    assert funcao(entrada, *args) == esperado
    assert funcao(esperado, *args) == esperado
    assert fmt.para_gravar(esperado, entrada, funcao, *args) == entrada
    if funcao != fmt.telefone:
        assert comparar_como(esperado) == comparar_como(entrada)


def test_edicao_distingue_limpeza_alteracao_e_ausencia():
    assert fmt.para_gravar("", "1130000000", fmt.telefone) == ""
    assert fmt.para_gravar("", None, fmt.telefone) is None
    assert fmt.para_gravar("1130000000", "11900000000", fmt.telefone) == "(11) 3000-0000"
    assert fmt.para_gravar("abc1234", "ABC1D23", fmt.placa) == "ABC-1234"


def test_tabela_preserva_numeros_e_trata_colunas_mistas():
    dados = [{"Valor (R$)": 1500.5, "KM real": "Em andamento", "Litros": None},
             {"Valor (R$)": 30.0, "KM real": 1800, "Litros": 10.25}]
    tabela = fmt.tabela(dados)
    pd.testing.assert_frame_equal(tabela.data, pd.DataFrame(dados))
    html = tabela.to_html()
    for esperado in ("1.500,50", "Em andamento", "1.800", "10,25", "—"):
        assert esperado in html
    assert fmt.numero(Decimal("6.1234"), 4) == "6,1234"
    assert fmt.numero(Decimal("-10.5"), 1) == "-10,5"
    with pd.option_context("styler.render.max_elements", 4):
        pd.testing.assert_frame_equal(fmt.tabela(dados), pd.DataFrame(dados))


@pytest.mark.skipif(not shutil.which("node"), reason="Node opcional para o teste da camada web")
def test_mascaras_do_navegador():
    subprocess.run(
        ["node", "tests/formatacao.cjs"], cwd=Path(__file__).resolve().parents[1],
        input=json.dumps(CASOS).encode(), check=True, timeout=20,
    )
