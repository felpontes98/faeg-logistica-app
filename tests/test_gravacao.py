"""Sessões reais com dados fictícios, SQLite temporário ou helper PostgreSQL."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

from database.models import (
    Base, CicloOperacional, Cliente, FreteFinanceiro, Local, Motorista, RascunhoViagem,
    RecebimentoFrete, Veiculo, Viagem, ViagemDespesa,
)
from database.rascunhos import salvar_rascunho
from faeg_app import gravacao as g
from faeg_app.cadastros import cadastro_conferido, conferir_local, ficha_atual, RevisarCadastro
from faeg_app.recebimentos import assinatura, registrar

DIA = date(2027, 1, 4)


@pytest.fixture
def fabrica(request, tmp_path):
    pg = getattr(request.config, "faeg_teste_pg", None)
    if pg is None:
        motor = create_engine("sqlite:///" + (tmp_path / "ficticio.db").as_posix())
    else:
        schema = "teste_" + uuid4().hex
        with pg.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA {schema}"))
        motor = pg.execution_options(schema_translate_map={None: schema})
    Base.metadata.create_all(motor)
    abrir = sessionmaker(bind=motor, autoflush=False)
    with abrir.begin() as db:
        db.add_all([Motorista(nome_completo="Teste", cpf="EXEMPLO", cnh_numero="EXEMPLO"),
                    Veiculo(descricao_marca="Van teste", placa="TESTE"),
                    Cliente(razao_social="Cliente A", cnpj_cpf="FICTICIO"),
                    Local(nome_local="A", cidade="Alfa", uf="SP"),
                    Local(nome_local="B", cidade="Beta", uf="MG")])
        db.flush()
        db.add(CicloOperacional(id_cliente=1, nome_operacao="Individual - V1"))
        db.flush()
        db.add(Viagem(id_ciclo=1, id_motorista=1, id_veiculo=1, id_local_coleta=1,
                     id_local_entrega=2, codigo_viagem="V1", id_frete_externo="FV000000001",
                     rota_origem="Alfa/SP", rota_destino="Beta/MG"))
        db.flush()
        db.add(FreteFinanceiro(id_viagem=1, id_cliente=1, valor_negociado_total=500))
    yield abrir
    if pg is None:
        motor.dispose()


def dados(ref):
    return dict(data_recebimento=DIA, tipo_parcela="Saldo", forma_pagamento="Pix",
                referencia=ref, valor_recebido=120)


def pagar(fabrica, ref, revisao=(), distinto=False):
    estado = {}
    with g.escrita(fabrica, estado) as db:
        registrar(db, 1, revisao, 500, dados(ref), distinto=distinto)
        g.confirmar(db, estado)


def historico(fabrica):
    with fabrica() as db:
        return assinatura(db.query(RecebimentoFrete).filter_by(cancelado=False).all())


def simultaneos(acao):
    barreira = Barrier(2)
    def executar(i):
        barreira.wait(timeout=10)
        try:
            acao(i)
            return "salvo"
        except (g.Conflito, RevisarCadastro):
            return "revisar"
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(executar, range(2))) == ["revisar", "salvo"]


def test_pix_duas_sessoes_mesma_referencia(fabrica):
    simultaneos(lambda i: pagar(fabrica, ("PIX-A", " pix-a ")[i]))
    assert len(historico(fabrica)) == 1
    assert historico(fabrica)[0][1] == 12000


def test_duas_parcelas_legitimas_e_nova_tentativa(fabrica):
    pagar(fabrica, "PIX-A")
    with pytest.raises(g.Conflito, match="registrado"):
        pagar(fabrica, "PIX-A", historico(fabrica))
    with pytest.raises(g.Conflito, match="mudaram"):
        pagar(fabrica, "PIX-B")
    pagar(fabrica, "PIX-B", historico(fabrica))
    assert [r[1] for r in historico(fabrica)] == [12000, 12000]


def test_referencia_incompleta_pede_prova(fabrica):
    pagar(fabrica, "")
    with pytest.raises(g.Conflito):
        pagar(fabrica, "PIX-B", historico(fabrica))
    with pytest.raises(g.Conflito):
        pagar(fabrica, "", historico(fabrica), distinto=True)
    pagar(fabrica, "PIX-B", historico(fabrica), distinto=True)
    assert len(historico(fabrica)) == 2


def test_revisao_diferente_mesmo_saldo(fabrica):
    pagar(fabrica, "PIX-A")
    vista = historico(fabrica)
    with fabrica.begin() as db:
        db.query(RecebimentoFrete).one().cancelado = True
    pagar(fabrica, "PIX-C")
    with pytest.raises(g.Conflito, match="mudaram"):
        pagar(fabrica, "PIX-B", vista)


def test_negociacao_ou_excedente_sem_aceite(fabrica):
    with g.escrita(fabrica, {}) as db:
        with pytest.raises(g.Conflito, match="negociação"):
            registrar(db, 1, (), 600, dados("A"))
        with pytest.raises(g.Conflito, match="acima"):
            registrar(db, 1, (), 500, dict(dados("A"), valor_recebido=501))
    assert not historico(fabrica)


def test_cadastro_em_duas_sessoes(fabrica):
    def abrir(i):
        placa = ["ABC-9876", "abc9876"][i]
        with cadastro_conferido(fabrica, Veiculo, [], None, placa=placa, renavam="") as db:
            db.add(Veiculo(placa=placa, descricao_marca="Van"))
            g.confirmar(db, {})
    simultaneos(abrir)
    with fabrica() as db:
        assert db.query(Veiculo).count() == 2


def test_cadastro_alterado_e_local_distinto(fabrica):
    anterior = dict(id_cliente=1, razao_social="Cliente A")
    with fabrica.begin() as db:
        db.get(Cliente, 1).razao_social = "Cliente B"
    with g.escrita(fabrica, {}) as db:
        with pytest.raises(g.Conflito):
            ficha_atual(db, Cliente, 1, anterior)
        with pytest.raises(g.Conflito):
            conferir_local(db, None, " a ", None, "", "", "", "Alfa", "SP")
        conferir_local(db, None, "Outra unidade", None, "", "", "", "Alfa", "SP")


@pytest.mark.parametrize("mudanca", ["frete", "valor", "ciclo"])
def test_ficha_aberta_nao_sobrescreve_outra_edicao(fabrica, mudanca):
    with fabrica() as db:
        aberta = g.versao_frete(db.get(Viagem, 1))
    with fabrica.begin() as db:
        frete = db.get(Viagem, 1)
        if mudanca == "frete":
            frete.rota_destino = "Novo destino"
        elif mudanca == "valor":
            frete.financeiro_frete.valor_negociado_total = 600
        else:
            frete.ciclo.km_retorno_operacional = 23
    with g.escrita(fabrica, {}) as db:
        with pytest.raises(g.Conflito):
            g.conferir(aberta, g.versao_frete(db.get(Viagem, 1)), "Ficha")


def test_rascunho_removido_nao_reaparece(fabrica):
    with g.escrita(fabrica, {}) as db:
        with pytest.raises(ValueError, match="removido"):
            salvar_rascunho(db, id_rascunho=77, titulo="Teste", form={}, saidas=[], despesas=[])
        assert db.query(RascunhoViagem).count() == 0


def test_despesas_simultaneas(fabrica):
    from database.despesas import registrar_despesa
    def tentativa(i):
        with g.escrita(fabrica, {}) as db:
            try:
                registrar_despesa(db, "Frete", 1, dict(tipo_despesa="Pedágio", quantidade=1,
                                  valor_unitario=15, data_despesa=DIA, descricao_detalhe="Teste",
                                  id_fornecedor=None, valor_total=15))
            except ValueError as exc:
                assert "Já existe" in str(exc)
                raise g.Conflito("Duplicada") from exc
            g.confirmar(db, {})
    simultaneos(tentativa)
    with fabrica() as db:
        assert db.query(ViagemDespesa).count() == 1


def falhar(db):
    raise OSError("erro de conexão fictício")


def test_rollback_antes_do_commit(fabrica):
    estado = {}
    with pytest.raises(OSError):
        with g.escrita(fabrica, estado) as db:
            registrar(db, 1, (), 500, dados("A"))
            falhar(db)
    assert not historico(fabrica) and not estado
    pagar(fabrica, "A")
    assert len(historico(fabrica)) == 1


@pytest.mark.parametrize("evento", ["before_commit", "after_commit"])
def test_falha_de_confirmacao(fabrica, evento):
    estado = {}
    with g.escrita(fabrica, estado) as db:
        registrar(db, 1, (), 500, dados("A"))
        event.listen(db, evento, falhar)
        if db.get_bind().dialect.name == "sqlite":
            with pytest.raises(g.Conflito, match="sem confirmação"):
                g.confirmar(db, estado, confirmado=True)
            assert g.PENDENTE in estado
        elif evento == "before_commit":
            with pytest.raises(g.Conflito, match="desfez"):
                g.confirmar(db, estado, confirmado=True)
            assert not estado
        else:
            g.confirmar(db, estado, confirmado=True)
            assert estado == {"confirmado": True}
    assert len(historico(fabrica)) == int(evento == "after_commit")


def test_pendente_nao_reenvia(fabrica, monkeypatch):
    estado = {g.PENDENTE: {"aplicar": {"viagem_ativa_id": 42}}}
    with pytest.raises(g.Conflito, match="sem confirmação"):
        with g.escrita(fabrica, estado):
            pytest.fail("Reenvio indevido")
    st = Mock(session_state=estado)
    monkeypatch.setattr(g, "resultado", lambda *_: "committed")
    g.verificar_pendencia(st, None)
    assert estado == {"viagem_ativa_id": 42}
    st.rerun.assert_called_once()
    assert not historico(fabrica)


def test_duas_abas_mesmo_frete_preservam_edicao_local(fabrica, monkeypatch):
    from faeg_app import core
    monkeypatch.setattr(core, "SessionLocal", fabrica)

    def abrir():
        tela = Mock(session_state={"viagem_ativa_id": 1})
        monkeypatch.setattr(core, "st", tela)
        core.carregar_estado_viagem(1, [])
        with fabrica() as db:
            assert not core._revalidar_na_sessao(db, tela.session_state["form_data"])
        return tela

    primeira, segunda = abrir(), abrir()
    for tela, carga in [(primeira, "Carga A"), (segunda, "Carga B")]:
        monkeypatch.setattr(core, "st", tela)
        tela.session_state["form_data"]["tipo_material"] = carga
        core.salvar_viagem_completa(1, [])
    assert primeira.toast.called, primeira.mock_calls
    assert segunda.warning.called and not segunda.toast.called, segunda.mock_calls
    assert segunda.session_state["form_data"]["tipo_material"] == "Carga B"
    assert "_conflito_frete" in segunda.session_state
    with fabrica() as db:
        assert db.get(Viagem, 1).tipo_material == "Carga A"


def test_rascunho_conflito_e_conversao_uma_vez(fabrica, monkeypatch):
    from faeg_app import core, rascunhos_ui as ui, vinculos
    from copy import deepcopy
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    monkeypatch.setattr(ui, "SessionLocal", fabrica)
    tela = Mock(session_state={"viagem_ativa_id": 0})
    monkeypatch.setattr(core, "st", tela)
    monkeypatch.setattr(ui, "st", tela)
    core.carregar_estado_viagem(0, [])
    form = tela.session_state["form_data"]
    form.update(mot_id=1, vei_id=1, cli_id=1, tipo_material="A", valor_negociado=200)
    with fabrica() as db:
        vinculos.registrar_coleta(form, core._dados_local(db.get(Local, 1)))
        vinculos.atualizar_local(form, "rota_destino", core._dados_local(db.get(Local, 2)))
    ui.salvar_rascunho_ativo()
    rid = tela.session_state["rascunho_ativo_id"]
    ui.retomar_rascunho(rid)
    antiga = deepcopy(tela.session_state)
    tela.session_state["form_data"]["tipo_material"] = "B"
    ui.salvar_rascunho_ativo()
    atual = deepcopy(tela.session_state)
    tela.session_state = antiga
    tela.reset_mock()
    ui.salvar_rascunho_ativo()
    assert tela.warning.called and not tela.toast.called
    core.salvar_viagem_completa(0, [])
    with fabrica() as db:
        assert db.query(Viagem).count() == 1
        assert db.get(RascunhoViagem, rid)
    tela.session_state = deepcopy(atual)
    tela.reset_mock()
    core.salvar_viagem_completa(0, [])
    assert tela.toast.called, tela.mock_calls
    tela.session_state = atual
    tela.reset_mock()
    core.salvar_viagem_completa(0, [])
    assert tela.warning.called and not tela.toast.called
    with fabrica() as db:
        assert db.query(Viagem).count() == 2
        assert db.query(Viagem).filter_by(tipo_material="B").count() == 1
        assert db.get(RascunhoViagem, rid) is None


def tela_recebimentos(fabrica, monkeypatch):
    from streamlit.testing.v1 import AppTest
    from faeg_app import core
    from faeg_app.pages import etapa_04_negociacao_recebimentos as etapa
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    monkeypatch.setattr(etapa, "SessionLocal", fabrica)
    g.limpar_consultas()
    app = AppTest.from_string("""
from types import SimpleNamespace
from faeg_app.core import carregar_estado_viagem
from faeg_app.pages.etapa_04_negociacao_recebimentos import render
carregar_estado_viagem(1, [])
render(SimpleNamespace(viagem_sel_id=1, menu_itens=list(range(11)), clientes_db=[]))
""")
    app.run(timeout=12)
    assert not app.exception
    return app


def test_interface_recibo_sem_referencia_e_confirmacao(fabrica, monkeypatch):
    pagar(fabrica, "")
    app = tela_recebimentos(fabrica, monkeypatch)

    def enviar():
        next(b for b in app.button if b.label == "Registrar Recebimento Confirmado").click().run()
        assert not app.exception
    next(w for w in app.number_input if w.key.endswith("_valor")).set_value(120.)
    next(w for w in app.text_input if w.key.endswith("_ref")).set_value("PIX-B")
    next(w for w in app.selectbox if w.key.endswith("_tipo")).set_value("Saldo")
    next(w for w in app.date_input if w.key.endswith("_data")).set_value(DIA)
    enviar()
    assert len(historico(fabrica)) == 1
    assert any("sem referência" in w.value for w in app.warning)
    next(w for w in app.checkbox if w.key.endswith("_distinto")).check()
    enviar()
    assert len(historico(fabrica)) == 2
    g.limpar_consultas()


def test_perda_da_conexao_na_hora_de_confirmar(fabrica):
    estado = {}
    with g.escrita(fabrica, estado) as db:
        registrar(db, 1, (), 500, dados("A"))
        conn = db.connection()
        @event.listens_for(conn, "commit", once=True)
        def interromper(conexao):
            conexao.connection.driver_connection.close()
        with pytest.raises(g.Conflito):
            g.confirmar(db, estado)
        if conn.engine.dialect.name == "postgresql":
            assert not estado
    assert not historico(fabrica)


def test_reconsulta_indisponivel_depois_confirmada(fabrica, monkeypatch):
    estado = {}
    with g.escrita(fabrica, estado) as db:
        engine = db.get_bind()
        registrar(db, 1, (), 500, dados("A"))
        event.listen(db, "after_commit", falhar)
        with monkeypatch.context() as falha:
            falha.setattr(g, "resultado", lambda *_: None)
            with pytest.raises(g.Conflito, match="sem confirmação"):
                g.confirmar(db, estado, recuperado=True)
    assert g.PENDENTE in estado and "recuperado" not in estado
    with pytest.raises(g.Conflito):
        with g.escrita(fabrica, estado):
            pytest.fail("Segunda gravação permitida")
    if engine.dialect.name == "postgresql":
        st = Mock(session_state=estado)
        g.verificar_pendencia(st, engine)
        assert estado == {"recuperado": True}
    assert len(historico(fabrica)) == 1


def test_novo_frete_igual_exige_aceite_da_lista_atual(fabrica, monkeypatch):
    from copy import deepcopy
    from faeg_app import core, vinculos
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    tela = Mock(session_state={"viagem_ativa_id": 0})
    monkeypatch.setattr(core, "st", tela)
    core.carregar_estado_viagem(0, [])
    form = tela.session_state["form_data"]
    form.update(mot_id=1, vei_id=1, cli_id=1, tipo_material="Nova carga",
                data_op=DIA, data_coleta=DIA, data_entrega=DIA, valor_negociado=250.55)
    with fabrica() as db:
        vinculos.registrar_coleta(form, core._dados_local(db.get(Local, 1)))
        vinculos.atualizar_local(form, "rota_destino", core._dados_local(db.get(Local, 2)))
    copia = deepcopy(tela.session_state)
    core.salvar_viagem_completa(0, [])
    assert tela.toast.called, tela.mock_calls
    tela.session_state = deepcopy(copia)
    core.salvar_viagem_completa(0, [])
    proposta = tela.session_state["_rever_novo_frete"]
    with fabrica() as db:
        assert db.query(Viagem).count() == db.query(CicloOperacional).count() == 2
    core.salvar_viagem_completa(0, [], confirmacao=proposta)
    assert tela.session_state["_rever_novo_frete"] == proposta
    core.salvar_viagem_completa(0, [], confirmacao=proposta, justificativa="Outra remessa")
    with fabrica() as db:
        assert db.query(Viagem).filter_by(justificativa_semelhanca="Outra remessa").count() == 1
    tela.session_state = copia
    core.salvar_viagem_completa(0, [], confirmacao=proposta, justificativa="Outra remessa")
    assert tela.session_state["_rever_novo_frete"] != proposta
    with fabrica() as db:
        assert db.query(Viagem).count() == db.query(CicloOperacional).count() == 3


def test_fornecedor_sem_documento_em_duas_sessoes(fabrica):
    from database.models import Fornecedor
    from faeg_app.cadastros import conferir_fornecedor_sem_cnpj
    def cadastrar(i):
        nome = ("Posto Exemplo", "posto  exemplo")[i]
        with cadastro_conferido(fabrica, Fornecedor, [], None, cnpj="") as db:
            conferir_fornecedor_sem_cnpj(db, None, nome, "", "Posto", "Alfa", "SP")
            db.add(Fornecedor(nome_fantasia=nome, categoria_servico="Posto", cidade="Alfa", uf="SP"))
            g.confirmar(db, {})
    simultaneos(cadastrar)
    with fabrica() as db:
        assert db.query(Fornecedor).count() == 1
        conferir_fornecedor_sem_cnpj(db, None, "Posto Exemplo", "", "Posto", "Beta", "SP")


def test_mesma_saida_e_segundo_percurso_legitimo(fabrica):
    from database.saidas_operacionais import salvar_saida
    from database.models import SaidaOperacional
    def sair(i):
        with g.escrita(fabrica, {}) as db:
            try:
                salvar_saida(db, id_ciclo=1, id_veiculo=1, descricao=("Coleta", "coleta ")[i],
                             data_inicio=DIA, km_saida_coletas=35.1)
            except ValueError as exc:
                assert "Saída já informada" in str(exc)
                raise g.Conflito(str(exc)) from exc
            g.confirmar(db, {})
    simultaneos(sair)
    with g.escrita(fabrica, {}) as db:
        salvar_saida(db, id_ciclo=1, id_veiculo=1, descricao="Coleta complementar",
                     data_inicio=DIA, km_saida_coletas=35.1)
        assert db.query(SaidaOperacional).count() == 2


def test_consulta_sem_resposta_nao_descarta_a_pendencia(monkeypatch):
    estado = {g.PENDENTE: {"aplicar": {"viagem_ativa_id": 2}}}
    tela = Mock(session_state=estado)
    g.controles_pendencia(tela)
    tela.button.assert_called_once()
    monkeypatch.setattr(g, "resultado", lambda *_: "in progress")
    g.verificar_pendencia(tela, None)
    tela.stop.assert_called_once()
    assert g.PENDENTE in estado and "viagem_ativa_id" not in estado
    monkeypatch.setattr(g, "resultado", lambda *_: "aborted")
    g.verificar_pendencia(tela, None)
    assert not estado
    tela.rerun.assert_called_once()


def _enviar_pix(app, valor, ref):
    next(w for w in app.number_input if w.key.endswith("_valor")).set_value(valor)
    next(w for w in app.text_input if w.key.endswith("_ref")).set_value(ref)
    next(w for w in app.selectbox if w.key.endswith("_tipo")).set_value("Saldo")
    next(w for w in app.date_input if w.key.endswith("_data")).set_value(DIA)
    next(b for b in app.button if b.label == "Registrar Recebimento Confirmado").click().run()
    assert not app.exception and not app.error


def test_recusa_mostra_saldo_e_comprovante_no_mesmo_envio(fabrica, monkeypatch):
    app = tela_recebimentos(fabrica, monkeypatch)
    pagar(fabrica, "PIX-A")  # A outra sessão gravou após a abertura da tela.
    next(w for w in app.text_input if w.key.endswith("_obs")).set_value("Conferir recibo")
    _enviar_pix(app, 120., "pix-a")
    assert any("pagamento já registrado" in w.value for w in app.warning)
    assert any("380,00" in w.value and "120,00" in w.value for w in app.markdown)
    assert any("PIX-A" in w.value.to_string() for w in app.dataframe)
    assert next(w for w in app.text_input if w.key.endswith("_obs")).value == "Conferir recibo"
    assert next(w for w in app.text_input if w.key.endswith("_ref")).value == "pix-a"
    assert len(historico(fabrica)) == 1
    app.run()
    assert not any("pagamento já registrado" in w.value for w in app.warning)
    assert len(historico(fabrica)) == 1
    g.limpar_consultas()


def test_cancelamento_exige_rever_historico_alterado(fabrica, monkeypatch):
    pagar(fabrica, "PIX-A")
    app = tela_recebimentos(fabrica, monkeypatch)
    pagar(fabrica, "PIX-B", historico(fabrica))
    motivo = "Referência errada no teste"
    next(w for w in app.text_input if "motivo_cancelamento" in w.key).set_value(motivo)

    def cancelar():
        next(b for b in app.button if b.label == "Confirmar Cancelamento do Recebimento").click().run()
        assert not app.exception and not app.error

    cancelar()
    assert len(historico(fabrica)) == 2
    assert any("mudou" in w.value for w in app.warning)
    assert any("PIX-B" in w.value.to_string() for w in app.dataframe)
    assert next(w for w in app.text_input if "motivo_cancelamento" in w.key).value == motivo
    cancelar()
    with fabrica() as db:
        assert db.get(RecebimentoFrete, 1).motivo_cancelamento == motivo
        assert not db.get(RecebimentoFrete, 2).cancelado
    assert len(historico(fabrica)) == 1
    g.limpar_consultas()


def test_excedente_so_com_aceite_da_proposta_atual(fabrica, monkeypatch):
    app = tela_recebimentos(fabrica, monkeypatch)
    _enviar_pix(app, 510., "PIX-A")

    def aceite():
        return next(w for w in app.checkbox if "acima do valor negociado" in w.label)

    assert not historico(fabrica)
    aceite().check()
    _enviar_pix(app, 510., "PIX-B")
    assert not historico(fabrica)
    assert not aceite().value
    aceite().check()
    _enviar_pix(app, 510., "PIX-B")
    assert len(historico(fabrica)) == 1
    _enviar_pix(app, 510., "PIX-B")
    assert any("pagamento já registrado" in w.value for w in app.warning)
    assert not any("acima do valor negociado" in w.label for w in app.checkbox)
    assert len(historico(fabrica)) == 1
    g.limpar_consultas()


def test_falha_transitoria_nao_exige_descartar_edicao(fabrica, monkeypatch):
    from faeg_app import core
    tela = Mock(session_state={"viagem_ativa_id": 1})
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    monkeypatch.setattr(core, "st", tela)
    core.carregar_estado_viagem(1, [])
    with fabrica() as db:
        assert not core._revalidar_na_sessao(db, tela.session_state["form_data"])
    tela.session_state["form_data"]["tipo_material"] = "Revisão manual"

    def desfeito(*args, **kwargs):
        raise g.Conflito("O banco desfez a operação.")

    with monkeypatch.context() as m:
        m.setattr(core, "confirmar", desfeito)
        core.salvar_viagem_completa(1, [])
    assert tela.warning.called and "_conflito_frete" not in tela.session_state, tela.mock_calls
    assert tela.session_state["form_data"]["tipo_material"] == "Revisão manual"
    with fabrica() as db:
        assert db.get(Viagem, 1).tipo_material != "Revisão manual"
    core.salvar_viagem_completa(1, [])
    with fabrica() as db:
        assert db.get(Viagem, 1).tipo_material == "Revisão manual"
