"""Separação das abas, das credenciais e das leituras em memória."""
from unittest.mock import Mock
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import Base, Cliente
from faeg_app import ambientes as a, core, virada
from tests.test_virada import URL, PREPARO, conexao, instalar


@pytest.mark.parametrize("entrada", [[""], ["oficial"], ["teste", "teste"], ["teste", "oficial"], ["neondb"]])
def test_parametro_invalido_nao_cai_em_producao(entrada):
    with pytest.raises(ValueError):
        a.pedido(entrada)


def test_aba_nao_muda_de_ambiente():
    assert a.pedido([]) is None
    assert a.pedido(["teste"]) == a.TESTE
    assert a.pedido([], a.TESTE) == a.TESTE
    with pytest.raises(ValueError):
        a.pedido(["teste"], a.OFICIAL)


def test_login_sem_parametro_nao_libera_oficial():
    app = AppTest.from_string("""
from types import SimpleNamespace
import streamlit as st
from faeg_app.ambientes import escolher
st.success(escolher(SimpleNamespace(virada_faeg=True)))
""")
    app.secrets["ambiente_teste"] = {"liberada": True}
    app.run()
    assert not app.exception and not app.success
    assert [x.key for x in app.button[:2]] == ["entrar_oficial", "entrar_testes"]
    assert "Operação oficial" in app.button[0].label
    assert "Ambiente de testes" in app.button[1].label
    app.button[1].click().run()
    assert app.success[0].value == "homologacao"
    app.query_params["ambiente"] = ["invalido"]
    app.run()
    assert app.error and not app.success


def test_perfil_oficial_nao_abre_teste(monkeypatch):
    monkeypatch.setattr(a.st, "secrets", {"migracao_manual": PREPARO,
                        "ambiente_teste": dict(PREPARO, url=URL.render_as_string())})
    impedir = Mock()
    monkeypatch.setattr(a, "_segundo_banco", impedir)
    with pytest.raises(ValueError):
        a.banco_teste()
    impedir.assert_not_called()


def test_vinculo_exclusivo(monkeypatch):
    url = URL.set(database=virada.HOMOLOGACAO[0], username=virada.HOMOLOGACAO[1])
    prep = dict(PREPARO, banco=url.database, usuario=url.username, backup_sha256="d"*64,
                url=url.render_as_string())
    real, teste = conexao(), conexao(url)
    cfg = {"migracao_manual": PREPARO, "ambiente_teste": prep}
    estado = {"_conta_faeg": "mesma"}
    prov = instalar(monkeypatch, real, estado, cfg)
    teste.engine.connect.return_value.__enter__.return_value = teste
    monkeypatch.setattr(a, "_segundo_banco", lambda u: (teste.engine, sessionmaker()))
    monkeypatch.setattr(virada, "_contrato_valido", lambda con: True)
    prov.ambiente = a.TESTE
    virada.exigir_liberacao(prov)
    assert a.motor_atual() is teste.engine
    assert a.arquivo("relatorio.xlsx") == "TESTE_relatorio.xlsx"
    virada.exigir_gravacao(teste, estado)
    with pytest.raises(virada.GravacaoBloqueada):
        virada.exigir_gravacao(real, estado)
    prov.ambiente = a.OFICIAL
    with pytest.raises(RuntimeError):
        virada.exigir_liberacao(prov)
    real.engine.connect.assert_not_called()
    prep["liberada"] = False
    with pytest.raises(ValueError):
        a.motor_atual()


def test_cache_de_cadastros_separa_ambientes(monkeypatch, tmp_path):
    ambientes = {}
    estado = [a.OFICIAL]
    for nome in [a.OFICIAL, a.TESTE]:
        motor = create_engine("sqlite:///" + (tmp_path / (nome + ".db")).as_posix())
        Base.metadata.create_all(motor)
        fabrica = sessionmaker(motor)
        with fabrica.begin() as db:
            db.add(Cliente(razao_social=nome, cnpj_cpf="FICT-001"))
        ambientes[nome] = (motor, fabrica, nome)
    monkeypatch.setattr(a, "_base", lambda: ambientes[estado[0]])
    core.carregar_listas_base.clear()
    try:
        for nome in (a.OFICIAL, a.TESTE) * 5:
            estado[0] = nome
            assert core.carregar_listas_base()[2][0]["razao_social"] == nome
    finally:
        core.carregar_listas_base.clear()
        for motor, _, _ in ambientes.values():
            motor.dispose()


def test_consultas_da_interface_nao_usam_fabrica_global():
    raiz = Path(__file__).parents[1]
    for pasta in ("faeg_app", "views"):
        for caminho in (raiz / pasta).rglob("*.py"):
            if caminho.name not in {"virada.py", "ambientes.py"}:
                codigo = caminho.read_text(encoding="utf8")
                assert "from database.connection import SessionLocal" not in codigo
                assert "from database.connection import engine" not in codigo
                assert "@st.cache_data" not in codigo


@pytest.mark.parametrize("origem,destino", [(a.TESTE,a.OFICIAL),(a.OFICIAL,a.TESTE)])
def test_troca_preserva_apenas_identidade_e_destino(origem, destino):
    estado = dict(_periodo_faeg=origem, _duplo_faeg=True, _conta_faeg="teste",
                  _liberacao_faeg="token anterior", form_data={"cli_id":31},
                  viagem_ativa_id=1, _mapas_consulta={"id": 10}, comprovante=b"x")
    params = {"ambiente":"teste"} if origem == a.TESTE else {}
    a._trocar(estado, params, origem)
    assert estado == dict(_periodo_faeg=destino, _duplo_faeg=True, _conta_faeg="teste")
    assert params == ({"ambiente":"teste"} if destino == a.TESTE else {})
    with pytest.raises(ValueError):
        a._trocar(estado, params, origem)


@pytest.mark.parametrize("bloqueio", [
    dict(_gravacao_pendente={"codigo":"123"}), dict(_troca_pendente=(1,2)),
    dict(_duplo_faeg=False), dict(_conta_faeg=None), dict(_periodo_faeg=a.OFICIAL)])
def test_sem_troca_quando_pendente_ou_invalida(bloqueio):
    estado = dict(_periodo_faeg=a.TESTE, _duplo_faeg=True, _conta_faeg="teste")
    estado.update(bloqueio)
    antes = estado.copy()
    params = {"ambiente":"teste"}
    with pytest.raises(ValueError):
        a._trocar(estado,params,a.TESTE)
    assert estado==antes and params=={"ambiente":"teste"}
