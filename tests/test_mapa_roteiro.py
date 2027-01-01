"""Mapa resumido para uma saída de um ciclo, sem rede ou credenciais."""
from io import BytesIO
from types import SimpleNamespace

from PIL import Image
from streamlit.testing.v1 import AppTest

from faeg_app import mapa_roteiro as mr, mapas, roteiro


def _ponto(cidade="Alfa", uf="SP", numero="12", tipo="building"):
    return mapas.Ponto("Ponto", -23., -46., tipo, cidade, uf, numero)


def test_uf_repetida_e_cep_preservado():
    local = SimpleNamespace(endereco_completo="Rua Azul, 12", cidade="Alfa SP", uf="SP", cep="00000-000")
    assert roteiro._endereco(local) == "Rua Azul, 12, Alfa, SP, 00000-000"
    assert local.cidade == "Alfa SP"


def test_ponto_nao_pode_mudar_de_cidade_uf_ou_numero():
    opcoes = [_ponto(cidade="Beta"), _ponto(uf="RJ"), _ponto(numero="13"),
              _ponto(tipo="city"), _ponto(cidade="Álfa")]
    assert mr._candidatos(opcoes, "Rua Azul, 12, Alfa, SP, 00000-000") == opcoes[-1:]


def test_sem_numero_mantem_municipio_sem_centro_generico(monkeypatch):
    consultas = []
    def busca(chave, rua):
        consultas.append(rua)
        return [_ponto(tipo="city")] if len(consultas) == 1 else [_ponto(numero="", tipo="street")]
    monkeypatch.setattr(mapas, "localizar", busca)
    assert mr._buscar("fake", "Rodovia Azul, s/n - Rural, Alfa, SP, 00000-000")
    assert consultas[-1] == "Rodovia Azul, Alfa, SP"


def test_uma_rota_enderecos_repetidos_uma_busca(monkeypatch):
    a, b = "Rua Azul, 12, Alfa, SP", "Rua Sol, 12, Alfa, SP"
    chamadas = []
    def buscar(chave, rua):
        chamadas.append(rua)
        return [mapas.Ponto(rua, -23.0, -45.1 if rua == b else -46.2, "street", "Alfa", "SP")]
    def caminho(chave, pontos, perfil):
        chamadas.append((len(pontos), perfil))
        return mapas.Caminho("balanced", 12, 31, (), ())
    monkeypatch.setattr(mapas, "localizar", buscar)
    monkeypatch.setattr(mapas, "caminho_unico", caminho)
    monkeypatch.setattr(mapas, "imagem", lambda *a: b"png")
    resultado = mr.gerar("fake", (a,b,a), "light_truck", {})
    assert resultado.km == 12 and resultado.aproximados == (1,2,3)
    assert chamadas == [a,b,(3,"light_truck")]


def test_tela_um_grupo_automatico_e_sem_repeticao(monkeypatch):
    chamadas = []
    falha = [False]
    def gerar(chave, ruas, perfil, locais):
        chamadas.append(ruas)
        if falha[0]:
            raise mapas.Indisponivel("Cota esgotada")
        png = BytesIO()
        Image.new("RGB",(12,12)).save(png,"PNG")
        return mr.Previa(png.getvalue(), 4.3, 22, ())
    monkeypatch.setattr(mr, "_chave", lambda: "local")
    monkeypatch.setattr(mr, "gerar", gerar)
    app = AppTest.from_string("""
import streamlit as st
from faeg_app import mapa_roteiro as mr, roteiro as r
from faeg_app.roteiro_ui import _contexto
grupos = [r.Grupo(f"Saída {i} · 02/01/2027 · Pessoa · ABC", (
    r.Tarefa(f"c:{i}", "Coleta", "Rua A", codigo=f"V{i}"),
    r.Tarefa(f"e:{i}", "Entrega", f"Rua B {i}", codigo=f"V{i}")), (), False)
    for i in (7,8)]
if st.toggle("Roteiro do motorista"):
    g = _contexto(grupos,"teste",8)
    if g:
        mr.exibir(r.agrupar(g.tarefas),"light_truck",not st.checkbox("Editado"))
        st.link_button("Abrir no Google Maps", "https://www.google.com/maps/")
""").run()
    assert not chamadas
    app.toggle[0].set_value(True).run()
    assert not app.exception and app.selectbox[0].value == 1 and not app.text
    assert chamadas == [("Rua A","Rua B 8")] and len(app.get("image")) == 1
    app.run()
    assert len(chamadas)==1
    app.checkbox[0].check().run()
    app.selectbox[0].set_value(0).run()
    assert len(chamadas)==1 and app.button[0].label=="Ver mapa" and not app.get("image")
    falha[0]=True
    app.button[0].click().run()
    assert app.info[0].value=="Cota esgotada" and app.get("link_button")
    app.run()
    assert len(chamadas)==2 and app.button[0].label=="Tentar novamente"
    falha[0]=False
    app.button[0].click().run()
    assert len(chamadas)==3 and len(app.get("image"))==1 and not app.exception
    app.session_state["_periodo_faeg"]="homologacao"
    app.checkbox[0].uncheck().run()
    assert len(chamadas)==4


def test_ponto_sem_municipio_nao_substitui_o_local():
    assert not mr._candidatos([_ponto(cidade="")], "Rodovia Azul, s/n - Zona Rural, Alfa, SP")


def test_resumo_longo_preserva_curvas_e_extremos():
    curva = tuple((i/10000., 2.0 if i == 1207 else 0.) for i in range(3494))
    traco = mapas._linha_mapa(curva)
    assert 3 <= len(traco) <= 180
    assert traco[0] == curva[0] and traco[-1] == curva[-1] and curva[1207] in traco
    assert sorted(traco) == list(traco)
    assert mapas._linha_mapa(curva[:50]) == curva[:50]


def test_imagem_preserva_todas_paradas_e_volta_sem_mudar_rota(monkeypatch):
    a = mapas.Ponto("Base", -23., -46., "building")
    b = mapas.Ponto("Outra", -23., -45., "building")
    ida = tuple((-46.+i/2000, -23.+(i%10)/10000) for i in range(2001))
    volta = ida[::-1]
    via = mapas.Caminho("balanced", 215., 225, (), (ida,volta))
    def conferir(chave, servico, params, corpo):
        assert servico == "mapa"
        assert len(corpo["markers"]) == 3
        assert len(corpo["geometries"]) == 2
        for trecho, bruto in zip(corpo["geometries"],(ida,volta)):
            pontos = trecho["value"]
            assert len(pontos) <= 180
            for i in (0,-1):
                assert (pontos[i]["lon"], pontos[i]["lat"]) == bruto[i]
        return b"png"
    monkeypatch.setattr(mapas,"_requisicao",conferir)
    assert mapas.imagem("teste",via,[a,b,a]) == b"png"
    assert via.km == 215. and via.minutos == 225 and via.linhas == (ida,volta)
