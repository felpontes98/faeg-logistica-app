"""Somente respostas fictícias e credencial inexistente."""
from io import BytesIO
from types import SimpleNamespace

import pytest
from PIL import Image
from streamlit.testing.v1 import AppTest

from database.models import Local, Viagem
from faeg_app import mapas as m, mapas_ui as ui, vinculos
from tests.test_gravacao import fabrica


PONTOS = [m.Ponto("Alfa", -23., -46., "building"), m.Ponto("Beta", -24., -46., "street")]


def _rota(trocar=False):
    return dict(features=[dict(properties=dict(distance=5600, time=820,
             legs=[dict(distance=5600, time=820)], waypoints=[dict(original_index=i) for i in [0, 1]]),
             geometry=dict(type="MultiLineString", coordinates=[[[-46, -23], [-46.1 if trocar else -46, -23.5],
                                                                  [-46, -24]]]))])


def test_cadastro_minimo():
    local = dict(nome_local="Portaria Fictícia", endereco_completo="Rua Azul, 20", contato_portaria="Não enviar",
                 cep="00000-000", cidade="Alfa", uf="SP", restricao_horario="Até 18h")
    assert m.endereco(local) == "Rua Azul, 20, Alfa, SP, 00000-000"
    assert m.endereco({}, "Alfa/SP") == "Alfa/SP"


@pytest.mark.parametrize("item", ["", "x", "a"*241, "contato 11 98765-4321", "Rua abc 654.321.987-00",
                                   "Rua teste. CPF", "a@b.c", "https://abc.invalid", "Rua\nOutro"])
def test_nao_envia_dados_indevidos(item):
    with pytest.raises(ValueError):
        m.revisar(["Rua Azul", item])


def test_coleta_primeiro():
    p = {"c:0": 1, "e:0": 2, "e:1": 3}
    assert m.ordenar(p, ["e:1", "c:0", "e:0"]) == [3, 1, 2]
    for ordem in [["e:0", "c:0", "e:1"], ["c:0", "c:0", "e:1"], ["c:0"]]:
        with pytest.raises(ValueError):
            m.ordenar(p, ordem)


def test_ficha_e_vinculados():
    a = dict(col_id=1, ent_id=2, codigo="V1")
    d = dict(outros=[dict(a, codigo="V2", status_viagem="Em Transporte"),
                     dict(a, codigo="V3", status_viagem="Cancelada")],
             pontos={1: dict(id_local=1, cidade="A"), 2: dict(id_local=2, cidade="B")})
    assert list(ui._paradas(a, d, False)) == ["c:0", "e:0"]
    assert list(ui._paradas(a, d, True)) == ["e:0", "c:2", "e:2"]


def test_alternativas(monkeypatch):
    def fake(chave, servico, params):
        assert servico == "rota" and params["mode"] == "light_truck"
        assert params["optimize_stops"] == "false"
        assert params["waypoints"] == "-23.000000,-46.000000|-24.000000,-46.000000"
        return _rota(params["type"] == "short")
    monkeypatch.setattr(m, "_requisicao", fake)
    vias, falhas = m.alternativas("sem-chave", PONTOS, "light_truck")
    assert not falhas and [x.criterio for x in vias] == ["balanced", "short"]
    assert vias[0].km == 5.6 and vias[0].minutos == 14
    with pytest.raises(ValueError):
        m.alternativas("", PONTOS[:1]*2, "drive")


@pytest.mark.parametrize("defeito", ["ordem", "vazio", "negativo", "infinito", "incompleto"])
def test_resposta_invalida(defeito):
    r = _rota()
    f = r["features"][0]
    if defeito == "ordem":
        f["properties"]["waypoints"].reverse()
    elif defeito == "vazio":
        f["geometry"]["coordinates"].clear()
    elif defeito == "negativo":
        f["properties"]["time"] = -2
    elif defeito == "infinito":
        f["properties"]["distance"] = float("inf")
    else:
        f["properties"]["legs"].clear()
    with pytest.raises(m.Indisponivel):
        m.interpretar(r, "balanced", PONTOS)


def test_sem_vazamento(monkeypatch):
    def erro(*args, **kwargs):
        raise OSError("segredo-ficticio")
    monkeypatch.setattr(m.request, "build_opener", erro)
    with pytest.raises(m.Indisponivel) as exc:
        m.localizar("segredo-ficticio", "Rua A")
    assert "segredo" not in str(exc.value)


def test_interface_salva(fabrica, monkeypatch):
    monkeypatch.setattr(ui, "SessionLocal", fabrica)
    with fabrica() as db:
        locais = [{k: getattr(l, k) for k in vinculos.CAMPOS_LOCAL} for l in db.query(Local)]
    ctx = SimpleNamespace(locais_db=locais)
    chamadas = []
    def simular(chave, servico, params, corpo=None):
        chamadas.append(servico)
        if servico == "busca":
            p = PONTOS[0 if "Alfa" in params["text"] else 1]
            return dict(results=[dict(formatted=p.texto, result_type=p.tipo, lat=p.lat, lon=p.lon, country_code="br")])
        if servico == "rota":
            return _rota(params["type"] == "short")
        assert len(corpo["markers"]) == 2
        arq = BytesIO()
        Image.new("RGB", (960, 560), "#ffffff").save(arq, format="PNG")
        return arq.getvalue()
    monkeypatch.setattr(m, "_requisicao", simular)
    t = AppTest.from_string("from faeg_app.mapas_ui import painel\nimport streamlit as st\npainel(st.session_state['ctx'], 1)")
    t.secrets["mapas"] = {"geoapify": "ficticio"}
    t.session_state["ctx"] = ctx
    t.run()
    t.toggle[0].set_value(True).run()
    assert not t.exception and not chamadas and [c.value for c in t.text_input] == ["Alfa, SP", "Beta, MG"]
    t.button[0].click().run()
    assert chamadas == ["busca", "busca"]
    t.selectbox[-1].set_value("drive").run()
    t.checkbox[-1].check().run()
    assert len(chamadas) == 2
    t.button[-1].click().run()
    assert not t.exception and chamadas == ["busca"]*2 + ["rota"]*3 + ["mapa"]*2
    assert len(t.radio[-1].options) == 2
    t.radio[-1].set_value("short").run()
    assert not t.exception and len(chamadas) == 7
    t.text_input[1].set_value("Outro ponto").run()
    assert not t.exception and not t.radio and len(chamadas) == 7
    with fabrica() as db:
        assert db.get(Viagem, 1).rota_destino == "Beta/MG"
        assert db.get(Local, 2).cidade == "Beta"
