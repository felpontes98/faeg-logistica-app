"""F03 v1.3.5. Cada caso de integração recebe um banco descartável e fictício."""
from datetime import date, time, timedelta
from copy import deepcopy
from unittest.mock import Mock

import pytest

from database.despesas import atualizar_rascunho, registrar_despesa
from database.models import Cliente, Local, RascunhoViagem, Viagem, ViagemDespesa
from database.rascunhos import abrir_rascunho
from database.saidas_operacionais import salvar_saida
from faeg_app import agenda, cadastros, conferencia, core, gravacao, rascunhos_ui, vinculos
from faeg_app.filtros import FiltrosPainel, clientes_sem_margem
from tests.test_gravacao import DIA, fabrica, tela_recebimentos


@pytest.fixture
def tela(fabrica, monkeypatch):
    for modulo in (core, rascunhos_ui):
        monkeypatch.setattr(modulo, "SessionLocal", fabrica)
    gravacao.limpar_consultas()

    def abrir(codigo=1):
        st = Mock(session_state={"viagem_ativa_id": codigo})
        for modulo in (core, rascunhos_ui):
            monkeypatch.setattr(modulo, "st", st)
        core.carregar_estado_viagem(codigo, [])
        form = st.session_state["form_data"]
        if codigo:
            with fabrica() as db:
                assert not core._revalidar_na_sessao(db, form)
            return form
        form.update(mot_id=1, vei_id=1, cli_id=1, tipo_material="Caixas", data_op=DIA,
                    data_coleta=DIA, data_entrega=DIA, valor_negociado=250)
        with fabrica() as db:
            vinculos.registrar_coleta(form, core._dados_local(db.get(Local, 1)))
            vinculos.atualizar_local(form, "rota_destino", core._dados_local(db.get(Local, 2)))
        return form
    yield abrir
    gravacao.limpar_consultas()


def salvar(codigo=1, **kw):
    core.salvar_viagem_completa(codigo, [], **kw)
    assert core.st.toast.called, (core.st.warning.call_args, core.st.error.call_args)


def test_data_por_frete_ciclo_com_edicao(tela, fabrica):
    assert tela()["data_op"] is None
    for i in (0, 1):
        tela(0).update(tipo_viagem="Ciclo", ciclo_nome="Fictício", nfe=str(11+i), data_op=DIA+timedelta(days=i))
        salvar(0)
    assert tela(2)["data_op"] == DIA
    tela(2)["data_op"] = date(2027, 1, 9)
    salvar(2)
    assert tela(2)["data_op"] == date(2027, 1, 9)
    assert tela(3)["data_op"] == DIA+timedelta(days=1)
    with fabrica() as db:
        a, b = db.get(Viagem, 2), db.get(Viagem, 3)
        assert a.ciclo is b.ciclo and a.ciclo.data_abertura == DIA and a.data_criacao


def test_capacidade_por_frete_e_saida_e_vencimento():
    veiculo = dict(placa="FIC1234", capacidade_carga_kg=800, capacidade_volume_m3=5)
    motorista = dict(cnh_validade=DIA-timedelta(days=1))
    f = dict(peso_kg=1100, volume_m3=7, data_coleta=DIA)
    avisos = list(conferencia.avisos_frota(f, motorista, veiculo))
    assert len(avisos) == 3 and "CNH" in avisos[0] and all("Frete" in a for a in avisos[1:])
    f.update(peso_kg=800, volume_m3=5)
    motorista.update(cnh_validade=DIA)
    assert not list(conferencia.avisos_frota(f, motorista, veiculo))
    avisos = list(conferencia.avisos_frota(f, motorista, veiculo, [dict(peso_kg=300, volume_m3=2)]))
    assert len(avisos) == 2 and all("Saída" in a for a in avisos)


@pytest.mark.parametrize("material,nfe", [(" CAIXAS  ", "Nf101, NF102"), ("Material", "nf-102; nf-101")])
def test_documentos_justificativa(tela, fabrica, material, nfe):
    tela(0).update(nfe="NF-101, NF-102")
    salvar(0)
    tela(0).update(tipo_material=material, nfe=nfe)
    core.salvar_viagem_completa(0, [])
    proposta = core.st.session_state["_rever_novo_frete"]
    core.salvar_viagem_completa(0, [], confirmacao=proposta, justificativa="   ")
    assert not core.st.toast.called
    salvar(0, confirmacao=proposta, justificativa="Segundo veículo de apoio")
    with fabrica() as db:
        assert db.get(Viagem, 3).justificativa_semelhanca == "Segundo veículo de apoio"


@pytest.mark.parametrize("adiant,saldo", [(600, 0), (0, 600), (499.99, 0), (1, 499.01), (0, 200)])
def test_previsao_invalida_sem_gravacao(tela, fabrica, adiant, saldo):
    tela().update(valor_adiant=adiant, valor_saldo=saldo)
    core.salvar_viagem_completa(1, [])
    assert "Etapa 4" in core.st.error.call_args.args[0]
    with fabrica() as db:
        assert not db.get(Viagem, 1).financeiro_frete.valor_adiantamento


@pytest.mark.parametrize("campo", ["w_val_adiant", "w_val_saldo"])
def test_previsao_acima_do_contrato_mostra_alerta(fabrica, monkeypatch, campo):
    app = tela_recebimentos(fabrica, monkeypatch)
    app.number_input(key=campo).set_value(600.).run()
    assert not app.exception and any("R$ 500,00" in x.value for x in app.warning)
    app.number_input(key=campo).set_value(100.).run()
    assert not app.exception and not any("Previsão de" in x.value for x in app.warning)
    f = app.session_state["form_data"]
    assert f["valor_adiant"] + f["valor_saldo"] == 500


def test_centavo_residual_e_rascunho(tela, fabrica):
    form = tela(0)
    form.update(perc_adiant=50, perc_saldo=50)
    core.st.session_state["w_val_negociado"] = 500.01
    core.on_valor_negociado_change()
    assert not conferencia.erro_previsao(form)
    form["valor_saldo"] = 0
    assert conferencia.erro_previsao(form) and rascunhos_ui.salvar_rascunho_ativo()
    with fabrica() as db:
        original = abrir_rascunho(db.get(RascunhoViagem, 1).conteudo_json)[0]
        assert original["valor_adiant"] == form["valor_adiant"] and not original["valor_saldo"]
        assert db.query(Viagem).count() == 1


def test_conclusao_sem_datas_bloqueia_sem_exigir_pagamento(tela, fabrica):
    form = tela()
    form.update(status_viagem="Concluída", hora_real_col=time(18), hora_real_ent=time(9))
    assert {p.etapa for p in agenda.validar(form) if p.bloqueia} == {5, 6}
    core.salvar_viagem_completa(1, [])
    assert not core.st.toast.called
    form.update(data_coleta=DIA, data_entrega=DIA)
    core.salvar_viagem_completa(1, [])
    assert not core.st.toast.called
    form["data_entrega"] = DIA + timedelta(days=1)
    salvar()
    with fabrica() as db:
        v = db.get(Viagem, 1)
        assert v.status_viagem == "Concluída" and not v.recebimentos and v.id_local_entrega == 2


def test_conclusao_sem_horas_tambem_exige_datas():
    assert {a.etapa for a in agenda.validar({"status_viagem": "Concluída"}) if a.bloqueia} == {5, 6}
    assert not any(a.bloqueia for a in agenda.validar({"hora_real_ent": time(9)}))


def test_reler_odometros_dentro_da_transacao(tela, fabrica):
    tela().update(status_viagem="Concluída", data_coleta=DIA, data_entrega=DIA)
    with fabrica.begin() as db:
        for ini, fim in ((100, 200), (150, 250)):
            salvar_saida(db, id_ciclo=1, id_veiculo=1, id_motorista=1, descricao=str(ini),
                         data_inicio=DIA, odometro_inicial=ini, odometro_final=fim, km_rota_principal=100)
    core.salvar_viagem_completa(1, [])
    assert "sobrepostos" in str(core.st.warning.call_args)
    with fabrica() as db:
        assert db.get(Viagem, 1).status_viagem != "Concluída"


def test_intervalos_no_mesmo_veiculo():
    outro = dict(vei_id=1, odo_ini=100, odo_fin=200)
    f = dict(vei_id=1, odo_ini=150, odo_fin=250)
    assert list(conferencia.pendencias_km(f, None, [outro]))
    f.update(odo_ini=200)
    assert not list(conferencia.pendencias_km(f, None, [outro]))
    f.update(vei_id=2, odo_ini=150)
    assert not list(conferencia.pendencias_km(f, None, [outro]))


def pedagio(ref=None, descricao="Praça Sul"):
    return dict(tipo_despesa="Pedágio", quantidade=1, valor_unitario=15, valor_total=15,
                data_despesa=DIA, descricao_detalhe=descricao, id_fornecedor=None, referencia_comprovante=ref)


def test_passagens_com_comprovantes_distintos(fabrica):
    for ref, descricao, aceitar in [("A-1", "Praça Sul", True), (None, "  PRACA   SUL", False),
                                    ("a1", "Saída", False), ("A-2", "PRAÇA SUL", True)]:
        with fabrica.begin() as db:
            if aceitar:
                registrar_despesa(db, "Frete", 1, pedagio(ref, descricao))
            else:
                with pytest.raises(ValueError, match="comprovante"):
                    registrar_despesa(db, "Frete", 1, pedagio(ref, descricao))
    with fabrica() as db:
        itens = db.query(ViagemDespesa).all()
        assert {v.referencia_comprovante for v in itens} == {"A-1", "A-2"}
        assert sum(v.valor_total for v in itens) == 30


def test_edicao_no_rascunho():
    itens = []
    atualizar_rascunho(itens, pedagio("01"))
    atualizar_rascunho(itens, pedagio("02"))
    with pytest.raises(ValueError):
        atualizar_rascunho(itens, pedagio("01"), indice=1, anterior=deepcopy(itens[1]))
    assert itens[1]["referencia_comprovante"] == "02"


def test_troca_de_ficha_com_falha_e_recuperacao(tela, fabrica, monkeypatch):
    form = tela(0)
    form.update(tipo_material="Manual")
    estado = core.st.session_state
    estado["despesas_temp"] = [dict(pedagio("C3"), valor_unitario=77, valor_total=77)]
    core._abrir_viagem_para_edicao(1, "1. Frota FAEG")
    core.resolver_troca("continuar")
    assert estado["viagem_ativa_id"] == 0 and form["tipo_material"] == "Manual"
    core._abrir_viagem_para_edicao(1, "1. Frota FAEG")
    with monkeypatch.context() as mp:
        mp.setattr(rascunhos_ui, "salvar_rascunho", Mock(side_effect=ValueError("Falha fictícia")))
        core.resolver_troca("guardar")
    assert estado["despesas_temp"][0]["valor_total"] == 77 and estado["viagem_ativa_id"] == 0
    assert estado["form_data"]["tipo_material"] == "Manual" and estado["_troca_pendente"]
    core.resolver_troca("guardar")
    assert estado["viagem_ativa_id"] == 1 and "_troca_pendente" not in estado
    with fabrica() as db:
        f, _, d = abrir_rascunho(db.get(RascunhoViagem, 1).conteudo_json)
        assert f["tipo_material"] == "Manual" and d[0]["valor_total"] == 77
    tela()["tipo_material"] = "Edição"
    core._abrir_viagem_para_edicao(0, "1. Frota FAEG")
    core.resolver_troca("guardar")
    assert core.st.session_state["viagem_ativa_id"] == 1
    core.resolver_troca("descartar")
    assert core.st.session_state["viagem_ativa_id"] == 0


def test_homonimos_e_margens():
    itens = [dict(id_cliente=i, cliente="Alfa", codigo_viagem=str(i), receita_base=valor,
                  tipo_viagem=tipo, financeiro_legado_ambiguo=False)
             for i, valor, tipo in [(1, 500, "Individual"), (2, 250, "Ciclo")]]
    assert clientes_sem_margem(itens) == {2}
    for i, valor in [(1, 500), (2, 250)]:
        registros, _ = FiltrosPainel(cliente=i).selecionar(itens, [])
        assert [v["receita_base"] for v in registros] == [valor]


def test_historico_sem_reescrever_original(tela, fabrica):
    tela(0).update(status_viagem="Concluída")
    salvar(0)
    with fabrica.begin() as db:
        db.get(Cliente, 1).razao_social = "Cliente B"
        db.get(Local, 2).cidade = "Outra"
    with fabrica() as db:
        v = db.get(Viagem, 2)
        alerta = conferencia.diferencas(v, db.get(Cliente, 1), v.local_coleta, v.local_entrega)
        assert "contratante" in alerta and "entrega" in alerta and v.rota_destino == "Beta/MG"
        conferencia.registrar_referencia(db, v, 1)
        assert v.referencia_cadastral["entrega"][2] == "Beta"


@pytest.mark.parametrize("campo,valor", [("cnpj_cpf", "123"), ("placa", "A1"), ("cpf", "123X4567890"),
                                          ("cnpj", "AA1122334455X1"), ("renavam", "12"),
                                          ("cnh_numero", "12"), ("placa", "ABC$1234")])
def test_identificador_invalido(campo, valor):
    assert not cadastros.formato_valido(campo, valor)
    tipo = next(t for t, (_, _, chaves) in cadastros.REGRAS.items() if campo in chaves)
    entradas = {k: "12345678901" for k in cadastros.REGRAS[tipo][2]}
    entradas[campo] = valor
    with pytest.raises(cadastros.RevisarCadastro):
        cadastros.conferir(tipo, None, entradas, [])


def test_formatos_e_legado():
    for campo, valor in [("placa", "ABC-1234"), ("placa", "abc1D23"), ("cnpj_cpf", "12.ABC.123/0001-45"),
                         ("cpf", "123.456.789-00"), ("renavam", "12345678901")]:
        assert cadastros.formato_valido(campo, valor)
    cadastros.conferir("Cliente", 4, dict(cnpj_cpf="123"), [dict(id_cliente=4, cnpj_cpf="123")])
    with pytest.raises(cadastros.RevisarCadastro):
        cadastros.conferir("Cliente", 4, dict(cnpj_cpf="124"), [dict(id_cliente=4, cnpj_cpf="123")])
