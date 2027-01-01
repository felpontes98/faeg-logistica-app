"""Apenas endereços sintéticos e sessões locais."""
from datetime import date
from urllib.parse import parse_qs, urlsplit

import pytest
from streamlit.testing.v1 import AppTest

from database.models import Local, Viagem, SaidaOperacional, CicloOperacional, TrechoOperacional, Motorista
from faeg_app import mapas, roteiro as r, roteiro_web as ui
from tests.test_gravacao import fabrica


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 6, 9, 10, 16, 17, 31, 150])
def test_continuidade(n):
    ruas = [f"Praça das Flores & Amêndoas, {i}, Cidade Teste, SP" for i in range(n)]
    partes, msg = r.preparar([("Coleta", rua) for rua in ruas])
    recebidos = []
    for p in partes:
        url = urlsplit(p.url)
        assert url.scheme == "https" and url.netloc == "www.google.com" and url.path == "/maps/dir/"
        assert msg.count(p.url) == 1 and len(p.url) <= 2048
        q = parse_qs(url.query)
        assert q["api"] == ["1"] and q["travelmode"] == ["driving"]
        via = q["waypoints"][0].split("|") if "waypoints" in q else []
        assert len(via) <= 3
        seq = q.get("origin", []) + via + q["destination"]
        assert seq == ruas[p.inicio-1:p.fim]
        if recebidos:
            assert seq[0] == recebidos[-1]
            seq = seq[1:]
        recebidos.extend(seq)
    assert recebidos == ruas and len(partes) == max(1, (n + 2) // 4)


def test_encoded_e_limite():
    partes, _ = r.preparar([("Coleta", "ç" * 143 + str(i)) for i in range(5)])
    assert len(partes) == 4 and all(len(p.url) <= 2048 for p in partes)
    with pytest.raises(ValueError, match="Encurte"):
        r.preparar([("Coleta", "ç" * 200), ("Entrega", "á" * 220)])


@pytest.mark.parametrize("rua", ["", "  ", "Teste | desvio", "Teste\nInstrução", "contato fulano",
                                 "Teste 11888888888", "http://teste", "Teste@local", "CPF 123", "www.teste"])
def test_bloquear(rua):
    with pytest.raises(ValueError):
        r.preparar([("Coleta", "Rua Alfa"), ("Entrega", rua)])


@pytest.fixture
def ciclo(fabrica):
    with fabrica.begin() as db:
        for i in (1, 2):
            db.get(Local, i).endereco_completo = f"Rua Teste, {i}"
        db.add(Local(id_local=3, nome_local="Nome secreto", cidade="Gama", uf="MG",
                     endereco_completo="Rua Final, 3", contato_portaria="privado"))
        db.add(CicloOperacional(id_ciclo=2, id_cliente=1, nome_operacao="Outro"))
        db.add(SaidaOperacional(id_saida=1, id_ciclo=1, id_motorista=1, id_veiculo=1, descricao="Teste"))
        db.flush()
        db.get(Viagem, 1).id_saida_coleta = 1
        for i in (2, 3, 4):
            db.add(Viagem(id_viagem=i, codigo_viagem=f"V{i}", id_ciclo=2 if i == 4 else 1,
                          id_saida_coleta=1 if i != 4 else None, id_motorista=1, id_veiculo=1,
                          id_local_coleta=2, id_local_entrega=3, status_viagem="Cancelada" if i == 3 else "Planejada"))
    return fabrica


def test_mesmo_local_sem_dados_internos(ciclo):
    with ciclo() as db:
        assert len(r.carregar(db, 1)[0].tarefas) == 2
        grupo, = r.carregar(db, 1, True)
        assert not db.new and not db.dirty and not db.deleted
        assert len(grupo.tarefas) == 4
        pontos = r.agrupar(grupo.tarefas)
        assert len(pontos) == 3 and pontos[1][0] == "Entrega + Coleta"
        urls, texto = r.preparar(pontos)
        assert all(x not in texto for x in ["V1", "V2", "Nome secreto", "privado", "R$", "streamlit", "TESTE"])
        assert parse_qs(urlsplit(urls[0].url).query)["waypoints"] == ["Rua Teste, 2, Beta, MG"]
        with pytest.raises(ValueError):
            r.carregar(db, 3, True)


def test_separar_saidas_e_mot(ciclo):
    with ciclo.begin() as db:
        db.add(SaidaOperacional(id_saida=2, id_ciclo=1, id_veiculo=1, descricao="Outra"))
        db.get(Viagem, 2).id_saida_coleta = 2
    with ciclo.begin() as db:
        assert len(r.carregar(db, 2, True)) == 2
        db.add(Motorista(id_motorista=2, nome_completo="Outro", cpf="OUTRO", cnh_numero="OUTRA"))
        db.get(Viagem, 2).id_saida_coleta = 1
        db.get(Viagem, 2).id_motorista = 2
    with ciclo() as db:
        a, b = r.carregar(db, 1, True)
        assert not a.divergente and b.divergente


def test_sem_saida_e_datas(ciclo):
    with ciclo.begin() as db:
        for i in (1, 2):
            db.get(Viagem, i).id_saida_coleta = None
    with ciclo.begin() as db:
        assert len(r.carregar(db, 1, True)) == 2
        for i in (1, 2):
            db.get(Viagem, i).data_coleta = date(2027, 2, 1)
    with ciclo() as db:
        assert len(r.carregar(db, 1, True)) == 1


def test_fts_e_trecho(ciclo):
    with ciclo.begin() as db:
        db.get(Viagem, 1).status_viagem = "Entregue"
        db.get(Viagem, 2).status_viagem = "Em Transporte"
        db.add(TrechoOperacional(id_saida=1, tipo_trecho="base", origem="Rua Base", destino="Rua Azul",
                                 observacoes="privado"))
    with ciclo() as db:
        g, = r.carregar(db, 1, True)
        assert [t.feita for t in g.tarefas] == [True, True, True, False]
        assert g.trechos == (("Rua Base", "Rua Azul"),)
        assert "privado" not in repr(g)


def test_dois_locais_distintos():
    a = r.Tarefa("e:1", "Entrega", "Mesmo endereço", local=1)
    b = r.Tarefa("c:2", "Coleta", "Mesmo endereço", local=2)
    with pytest.raises(ValueError, match="distintos"):
        r.agrupar([a, b])


def test_mesmo_endereco_em_retorno():
    a = r.Tarefa("c:1", "Coleta", "Rua Alfa")
    b = r.Tarefa("e:1", "Entrega", "Rua Beta")
    assert len(r.agrupar([a, b, a])) == 3
    with pytest.raises(ValueError, match="coleta"):
        mapas.ordenar({a.chave: a, b.chave: b}, [b.chave, a.chave])


def _app(db, monkeypatch, ficha=False):
    monkeypatch.setattr(ui, "sessao", db)
    def proibido(*a, **kw):
        raise AssertionError("sem chamadas externas")
    monkeypatch.setattr(mapas, "_requisicao", proibido)
    app = AppTest.from_string("""
import streamlit as st
from faeg_app.roteiro_web import consultar, abrir
if st.button("Ver roteiro do motorista", on_click=abrir, args=(1,)):
    pass
if st.toggle("Roteiro do motorista", key="modo_roteiro"):
    consultar([dict(id_viagem=1, codigo_viagem="V1", status="Aberta", cliente="Exemplo",
                    ciclo="C1", tipo_viagem="Ciclo")])
""")
    app.session_state["_periodo_faeg"] = "homologacao"
    app.run()
    assert not app.exception and not app.code
    if ficha:
        app.button[0].click().run()
    else:
        app.toggle[0].set_value(True).run()
    assert not app.exception and not app.code
    return app


@pytest.mark.parametrize("ficha", [True, False])
def test_ui(ciclo, monkeypatch, ficha):
    a = _app(ciclo, monkeypatch, ficha)
    a.button[-1].click().run()
    assert not a.exception and "TESTE" in a.code[0].value and "Entrega + Coleta" in a.code[0].value
    a.button(key="rot_voltar").click().run()
    next(c for c in a.checkbox if "Ajustar ordem" in c.label).check().run()
    a.text_input[-1].set_value("Rua Nova, 99, Teste, MG").run()
    assert not a.exception and not a.code
    a.button[-1].click().run()
    assert "Rua Nova" in a.code[0].value
    a.button(key="rot_voltar").click().run()
    with ciclo.begin() as db:
        assert db.get(Local, 3).endereco_completo == "Rua Final, 3"
        db.get(Local, 3).endereco_completo = "Cadastro modificado"
    a.run()
    assert not a.exception and not a.code
    a.toggle[0].set_value(False).run()
    assert not a.code and not a.radio


def test_ui_endereco_incompleto(ciclo, monkeypatch):
    with ciclo.begin() as db:
        db.get(Local, 2).endereco_completo = None
    a = _app(ciclo, monkeypatch)
    assert not a.exception and a.warning and not a.code
    assert not any("Conferi" in c.label for c in a.checkbox)


def test_nota_interna_nao_compartilhada(ciclo):
    with ciclo.begin() as db:
        db.get(Local, 2).observacao_interna = "Não enviar #45"
        db.get(Viagem, 1).motorista.observacao_interna = "Segredo"
        grupo, = r.carregar(db, 1, True)
        assert any(nota=="Não enviar #45" for t in grupo.tarefas for _,nota in t.avisos)
        partes, texto = r.preparar(r.agrupar(grupo.tarefas), teste=True)
        assert "Segredo" not in texto and "Não enviar" not in texto and "TESTE" in texto
        url = urlsplit(r.whatsapp(texto))
        assert url.netloc=="wa.me" and url.path=="/"
        assert parse_qs(url.query)=={"text":[texto]}
        assert partes[0].url in texto and r.whatsapp(texto*10) is None


def test_observacao_condicional_escapada(monkeypatch):
    from faeg_app import observacoes as obs
    notas = []
    monkeypatch.setattr(obs.st, "html", notas.append)
    for registro in [None, {}, {"observacao_interna":"  "}]:
        obs.aviso(registro,"Cliente")
    assert not notas
    obs.aviso({"observacao_interna":"<script>Teste</script>"},"<local>")
    assert len(notas)==1 and "&lt;local&gt;" in notas[0] and "<script>" not in notas[0]
