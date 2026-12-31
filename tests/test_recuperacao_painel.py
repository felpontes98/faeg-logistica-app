"""A recuperação só usa o banco descartável de cada teste."""
from copy import deepcopy
from datetime import datetime, time, timedelta
from unittest.mock import Mock

import pytest

from database.models import CopiaPreenchimento, Local, RascunhoViagem, RecebimentoFrete, Viagem
from faeg_app import core, gravacao, rascunhos_ui, recuperacao as rec, rotas, vinculos
from faeg_app.painel import resumo_do_dia
from tests.test_gravacao import DIA, fabrica, simultaneos


@pytest.fixture
def tela(fabrica, monkeypatch):
    t = Mock(session_state={"viagem_ativa_id": 0, "_conta_faeg": "titular-teste-a"})
    for modulo in (core, rascunhos_ui):
        monkeypatch.setattr(modulo, "SessionLocal", fabrica)
        monkeypatch.setattr(modulo, "st", t)
    core.carregar_estado_viagem(0, [])
    gravacao.limpar_consultas()
    yield t
    gravacao.limpar_consultas()


def gravar_copia(fabrica, tela, etapa=2):
    s = tela.session_state
    s["form_data"]["tipo_material"] = "Caixas"
    rec.guardar(fabrica, s, etapa)
    return s["_copia"]["codigo"], s["_copia"]["revisao"]


@pytest.mark.parametrize("fase", ["origem", "manutencao"])
def test_virada_preserva_inventario_sem_copias(fase, tela, monkeypatch):
    from faeg_app import recuperacao_ui as ui
    monkeypatch.setattr(ui, "st", tela)
    abrir = Mock(side_effect=AssertionError("Não consultar ou gravar nesta fase"))
    s = tela.session_state
    s.update(_periodo_faeg=fase, _auto_ativo=True)
    s["form_data"]["tipo_material"] = "Volumes fictícios"
    ui.preferencias()
    tela.toggle.assert_not_called()
    tela.caption.assert_called_once()
    ui.proteger_ficha(2)
    rec.guardar(abrir, s, 2)
    assert rec.listar(abrir, s) == [] and "_copia" not in s
    for acao in (rec.retomar, rec.descartar):
        with pytest.raises(gravacao.Conflito, match="liberação"):
            acao(abrir, s, "anterior", 1)
    abrir.assert_not_called()


def test_producao_liberada_ativa_copias(fabrica, tela):
    tela.session_state["_periodo_faeg"] = "producao"
    codigo, revisao = gravar_copia(fabrica, tela)
    assert codigo and revisao == 1
    with fabrica() as db:
        assert db.get(CopiaPreenchimento, codigo) is not None


def nova(conta="titular-teste-a"):
    return {"_conta_faeg": conta}


def test_copia_nova_sem_efeito_em_relatorios_ou_cadastros(fabrica, tela):
    s = tela.session_state
    s.update(rec_1_valor=230, anexo=b"teste", _pedido_execucao="nao-repetir", senha="teste")
    rec.guardar(fabrica, s, 1)
    assert not rec.listar(fabrica, nova())
    codigo, revisao = gravar_copia(fabrica, tela)
    rec.guardar(fabrica, s, 5)
    assert s["_copia"]["revisao"] == revisao
    s["form_data"]["nfe"] = "234"
    rec.guardar(fabrica, s, 2)
    assert s["_copia"]["revisao"] == revisao + 1
    assert not rec.listar(fabrica, s)
    assert len(rec.listar(fabrica, nova())) == 1
    with fabrica() as db:
        copia = db.get(CopiaPreenchimento, codigo)
        assert not any(v in copia.conteudo for v in ("rec_1_valor", "anexo", "nao-repetir", "senha", "titular-teste-a"))
        assert db.query(Viagem).count() == 1
        assert db.query(RascunhoViagem).count() == db.query(RecebimentoFrete).count() == 0
    assert len(core.carregar_todas_viagens_consulta()[0]) == 1
    s["form_data"].update(nfe="", tipo_material="")
    rec.guardar(fabrica, s, 2)
    assert not rec.listar(fabrica, nova())


@pytest.mark.parametrize("opcao", [{"_auto_ativo": False}, {"_conta_faeg": None},
                                  {gravacao.PENDENTE: {"xid": "9"}}, {"_conflito_frete": "Conferir"},
                                  {"loaded_viagem_id": 17}])
def test_sem_copia_em_estado_inseguro(fabrica, tela, opcao):
    s = tela.session_state
    s.update(opcao)
    s["form_data"]["tipo_material"] = "Caixas"
    rec.guardar(fabrica, s, 2)
    assert not rec.listar(fabrica, nova())


def test_datas_horas_rotas_e_itens_provisorios(fabrica, tela):
    s = tela.session_state
    form = s["form_data"]
    form.update(data_coleta=DIA, hora_real_col=time(12, 30), janela_entrega_inicio=time(13),
                janela_entrega_fim=time(18))
    rotas.editar(form, rotas.ORIGEM, "Origem manual")
    s["despesas_temp"] = [dict(data_despesa=DIA, valor_total=77)]
    s["saidas_provisorias"] = [dict(data_inicio=DIA, descricao="Trajeto local")]
    ref = gravar_copia(fabrica, tela, 7)
    salvo = rec.retomar(fabrica, nova(), *ref)
    assert salvo["_copia"]["etapa"] == 7
    assert salvo["despesas_temp"] == s["despesas_temp"]
    assert salvo["saidas_provisorias"] == s["saidas_provisorias"]
    assert salvo["form_data"]["hora_real_col"] == time(12, 30)
    assert salvo["form_data"]["janela_entrega_inicio"] == time(13)
    assert salvo["form_data"]["janela_entrega_fim"] == time(18)
    assert salvo["form_data"]["data_coleta"] == DIA
    assert salvo["form_data"]["rota_origem"] == "Origem manual"


def test_outra_conta_nao_lista_nem_retoma_ou_exclui(fabrica, tela):
    ref = gravar_copia(fabrica, tela)
    b = nova("titular-teste-b")
    assert not rec.listar(fabrica, b)
    for funcao in (rec.retomar, rec.descartar):
        with pytest.raises(gravacao.Conflito):
            funcao(fabrica, b, *ref)
    assert len(rec.listar(fabrica, nova())) == 1


def test_duas_abas_so_uma_retoma_sem_sobrescrever(fabrica, tela):
    ref = gravar_copia(fabrica, tela)
    simultaneos(lambda _: rec.retomar(fabrica, nova(), *ref))
    s = tela.session_state
    s["form_data"]["tipo_material"] = "Alterado na aba antiga"
    with pytest.raises(gravacao.Conflito):
        rec.guardar(fabrica, s, 2)
    with pytest.raises(gravacao.Conflito), fabrica.begin() as db:
        rec.consumir(db, s)
    assert not rascunhos_ui.salvar_rascunho_ativo()
    with fabrica() as db:
        assert db.query(RascunhoViagem).count() == 0
    assert rec.listar(fabrica, nova())[0]["previa"].endswith("Caixas")


@pytest.mark.parametrize("conteudo", ["{", "null", '{"formato": 2}', '{"formato": 1, "etapa": 99}'])
def test_copia_ilegivel_nao_impede_retornar_a_outra(fabrica, tela, conteudo):
    ruim = gravar_copia(fabrica, tela)
    tela.session_state.pop("_copia")
    boa = gravar_copia(fabrica, tela)
    with fabrica.begin() as db:
        db.get(CopiaPreenchimento, ruim[0]).conteudo = conteudo
    opcoes = {r["codigo"]: r for r in rec.listar(fabrica, nova())}
    assert len(opcoes) == 2 and opcoes[ruim[0]]["incompativel"]
    with pytest.raises(gravacao.Conflito, match="ilegível"):
        rec.retomar(fabrica, nova(), *ruim)
    assert rec.retomar(fabrica, nova(), *boa)["form_data"]["tipo_material"] == "Caixas"
    rec.descartar(fabrica, nova(), *ruim)
    assert len(rec.listar(fabrica, nova())) == 1


def test_falha_na_transacao_preserva_copia(fabrica, tela):
    ref = gravar_copia(fabrica, tela)
    with pytest.raises(OSError), fabrica.begin() as db:
        rec.consumir(db, tela.session_state)
        db.flush()
        raise OSError("Falha simulada")
    assert rec.retomar(fabrica, nova(), *ref)["form_data"]["tipo_material"] == "Caixas"


def test_falha_ao_atualizar_conserva_ultima_copia_e_edicao(fabrica, tela, monkeypatch):
    ref = gravar_copia(fabrica, tela)
    s = tela.session_state
    s["form_data"]["tipo_material"] = "Texto mais recente"
    with monkeypatch.context() as mp:
        mp.setattr(rec, "confirmar", Mock(side_effect=OSError("Desconectado")))
        with pytest.raises(OSError):
            rec.guardar(fabrica, s, 2)
    assert s["form_data"]["tipo_material"] == "Texto mais recente"
    assert rec.retomar(fabrica, nova(), *ref)["form_data"]["tipo_material"] == "Caixas"


def test_prazo_nao_recupera_expirada_e_limpa_na_proxima_gravacao(fabrica, tela, monkeypatch):
    instante = datetime(2027, 1, 5, 10)
    monkeypatch.setattr(rec, "agora", lambda: instante)
    ref = gravar_copia(fabrica, tela)
    instante += timedelta(days=7)
    assert not rec.listar(fabrica, nova())
    with pytest.raises(gravacao.Conflito):
        rec.retomar(fabrica, nova(), *ref)
    tela.session_state.pop("_copia")
    gravar_copia(fabrica, tela)
    with fabrica() as db:
        assert db.get(CopiaPreenchimento, ref[0]) is None


def test_nao_substitui_ficha_ou_rascunho_manual_mais_novo(fabrica, tela):
    assert rascunhos_ui.salvar_rascunho_ativo()
    ref = gravar_copia(fabrica, tela)
    with pytest.raises(gravacao.Conflito, match="Guarde"):
        rec.retomar(fabrica, tela.session_state, *ref)
    with fabrica.begin() as db:
        db.get(RascunhoViagem, tela.session_state["rascunho_ativo_id"]).titulo = "Outra sessão"
    with pytest.raises(gravacao.Conflito, match="mudou"):
        rec.retomar(fabrica, nova(), *ref)
    assert rec.listar(fabrica, nova())


def test_viagem_recuperada_grava_uma_vez_e_consumo_atomico(fabrica, tela):
    form = tela.session_state["form_data"]
    form.update(mot_id=1, vei_id=1, cli_id=1, valor_negociado=200, data_op=DIA)
    with fabrica() as db:
        vinculos.registrar_coleta(form, core._dados_local(db.get(Local, 1)))
        vinculos.atualizar_local(form, "rota_destino", core._dados_local(db.get(Local, 2)))
    ref = gravar_copia(fabrica, tela)
    tela.session_state = {**nova(), **rec.retomar(fabrica, nova(), *ref)}
    anterior = deepcopy(tela.session_state)
    core.salvar_viagem_completa(0, [])
    assert tela.toast.called, tela.mock_calls
    assert not rec.listar(fabrica, nova())
    tela.reset_mock()
    tela.session_state = anterior
    core.salvar_viagem_completa(0, [])
    assert tela.warning.called and not tela.toast.called
    with fabrica() as db:
        assert db.query(Viagem).count() == 2


def test_painel_vazio():
    assert resumo_do_dia([], DIA) == ([], 0, {})


def test_painel_distingue_datas_cancelamentos_transporte_e_caixa():
    base = dict(status="Planejada", data_coleta=DIA, data_entrega=DIA, cliente="Teste",
                valor_saldo=100, receita_base=100, saldo_a_receber=100, data_prevista_saldo=DIA)
    casos = [{}, {"status":"Em Transporte"}, {"status":"Entregue"}, {"status":"Concluída"},
             {"status":"Cancelada"}, {"coletado":True, "data_entrega":DIA+timedelta(days=1)},
             {"entregue":True}, {"data_entrega":None, "data_coleta":DIA-timedelta(days=1)},
             {"data_entrega":None, "data_coleta":None, "financeiro_legado_ambiguo":True}]
    viagens = [dict({**base, **c}, id_viagem=i, codigo_viagem=f"V{i}", id_frete=f"F{i}")
               for i, c in enumerate(casos)]
    paradas, em_rota, saldos = resumo_do_dia(viagens, DIA)
    assert [(p["id"], p["tipo"]) for p in paradas] == [
        (7, "coleta"), (0, "coleta"), (0, "entrega"), (1, "entrega")]
    assert em_rota == 1
    assert saldos == {"Vence hoje": 70000}
