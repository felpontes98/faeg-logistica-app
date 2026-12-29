"""F03 v1.3.4. Duas conexões e formulários fictícios, sem acessar a base da aplicação."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from pathlib import Path
from threading import Barrier
from unittest.mock import Mock

import openpyxl
import pytest
from sqlalchemy import inspect

from database.models import (
    Base, Cliente, FreteFinanceiro, Local, RecebimentoFrete, Viagem, ViagemDespesa,
)
from database.fechamento_ciclos import consolidar_ciclos
from database.despesas import registrar_despesa
from faeg_app import gravacao as g, recebimentos as r
from tests.test_gravacao import (
    DIA, dados, fabrica, pagar, historico, simultaneos, tela_recebimentos, _enviar_pix,
)


def outro(abrir, *, mesmo_cliente=True, numero=2):
    with abrir.begin() as db:
        if not mesmo_cliente:
            db.add(Cliente(razao_social="Outro fictício", cnpj_cpf="TESTE-B"))
            db.flush()
        db.add(Viagem(id_ciclo=1, id_motorista=1, id_veiculo=1, id_local_coleta=1,
                      id_local_entrega=2, codigo_viagem=f"V{numero}", id_frete_externo=f"FV{numero}"))
        db.flush()
        db.add(FreteFinanceiro(id_viagem=numero, id_cliente=1 if mesmo_cliente else 2, valor_negociado_total=500))


def pix(abrir, viagem, valor, *, ref="PG-TESTE", total=None, aceite=None, data=DIA):
    with g.escrita(abrir, {}) as db:
        r.registrar(db, viagem, (), 500, dict(dados(ref), valor_recebido=valor, data_recebimento=data),
                    total_pix=total, aceite_pix=aceite)
        g.confirmar(db, {})


def parcelas(abrir):
    with abrir() as db:
        return r.parcelas_pix(db.query(RecebimentoFrete), "PG-TESTE")


def test_referencia_entre_fretes_simultaneos(fabrica):
    outro(fabrica)
    simultaneos(lambda i: pix(fabrica, i+1, 120, ref=("PG-TESTE", " pg- teste ")[i]))
    assert len(parcelas(fabrica)) == 1 and parcelas(fabrica)[0][3:] == (12000, 12000)


def test_pix_sem_id_em_fretes_distintos(fabrica):
    outro(fabrica)
    pix(fabrica, 1, 120, ref="")
    for ref in ("", "PG-OUTRO"):
        with pytest.raises(g.Conflito, match="sem referência"):
            pix(fabrica, 2, 120, ref=ref)
    assert len(historico(fabrica)) == 1
    pix(fabrica, 2, 120, ref="PG-OUTRO", data=DIA + timedelta(days=1))
    assert len(historico(fabrica)) == 2


def test_pix_sem_id_exige_conferencia_de_outra_ficha(fabrica, monkeypatch):
    outro(fabrica)
    pix(fabrica, 2, 120, ref="")
    app = tela_recebimentos(fabrica, monkeypatch)
    _enviar_pix(app, 120., "PIX-NOVO")
    assert len(historico(fabrica)) == 1
    assert any("Falta um ID" in w.value for w in app.warning)
    next(w for w in app.checkbox if w.key.endswith("_distinto")).check()
    _enviar_pix(app, 120., "PIX-NOVO")
    assert len(historico(fabrica)) == 2
    g.limpar_consultas()


def test_divisao_e_estorno(fabrica):
    outro(fabrica)
    with pytest.raises(g.Conflito, match="confirme"):
        pix(fabrica, 1, 70, total=120)
    pix(fabrica, 1, 70, total=120, aceite=())
    vista = parcelas(fabrica)
    for kw in (dict(total=120), dict(total=120, aceite=()), dict(total=121, aceite=vista),
               dict(total=120, aceite=vista, data=DIA+timedelta(days=1))):
        with pytest.raises(g.Conflito):
            pix(fabrica, 2, 50, **kw)
    with pytest.raises(g.Conflito):
        pix(fabrica, 2, 50.01, total=120, aceite=vista)
    pix(fabrica, 2, 50, total=120, aceite=vista)
    assert sum(p[3] for p in parcelas(fabrica)) == 12000
    with fabrica.begin() as db:
        db.query(RecebimentoFrete).filter_by(id_viagem=1).one().cancelado=True
    pix(fabrica, 1, 70, total=120, aceite=parcelas(fabrica))
    assert sum(p[3] for p in parcelas(fabrica)) == 12000
    with fabrica() as db:
        assert db.query(RecebimentoFrete).count() == 3


def test_duas_telas_disputam_ultima_parcela(fabrica):
    outro(fabrica)
    outro(fabrica, numero=3)
    pix(fabrica, 1, 70, total=120, aceite=())
    vista = parcelas(fabrica)
    simultaneos(lambda i: pix(fabrica, i+2, 50, total=120, aceite=vista))
    assert [p[3] for p in parcelas(fabrica)] == [7000,5000]


def test_divisao_entre_contratantes_e_legado(fabrica):
    outro(fabrica, mesmo_cliente=False)
    pix(fabrica, 1, 70, total=120, aceite=())
    with pytest.raises(g.Conflito, match="contratante"):
        pix(fabrica, 2, 50, total=120, aceite=parcelas(fabrica))
    with fabrica.begin() as db:
        db.query(RecebimentoFrete).one().total_comprovante_pix=None
    with pytest.raises(g.Conflito, match="registrado"):
        pix(fabrica, 2, 50, total=120, aceite=parcelas(fabrica))


def test_duas_referencias_legitimas(fabrica):
    outro(fabrica)
    pix(fabrica, 1, 120)
    pix(fabrica, 2, 120, ref="PG-OUTRO")
    assert sum(p[1] for p in historico(fabrica)) == 24000


def abrir_ficha(fabrica, monkeypatch):
    from faeg_app import core
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    monkeypatch.setattr(core, "st", Mock(session_state={"viagem_ativa_id":1}))
    g.limpar_consultas()
    core.carregar_estado_viagem(1, [])
    form=core.st.session_state["form_data"]
    with fabrica() as db:
        assert not core._revalidar_na_sessao(db,form)
    return core,form


def test_mudanca_contratante_depois_de_pagamento(fabrica,monkeypatch):
    from faeg_app import vinculos
    with fabrica.begin() as db:
        db.add(Cliente(razao_social="Outro",cnpj_cpf="OUTRO"))
    core,f=abrir_ficha(fabrica,monkeypatch)
    f["tipo_material"]="Edição manual"
    vinculos.trocar_cliente(f,2)
    with fabrica() as db:
        vinculos.registrar_coleta(f,core._dados_local(db.get(Local,1)))
    pagar(fabrica,"PIX-A")
    core.salvar_viagem_completa(1,[])
    assert "contratante original" in str(core.st.warning.call_args)
    assert f["tipo_material"]=="Edição manual" and f["cli_id"]==2
    with fabrica() as db:
        assert db.get(FreteFinanceiro,1).id_cliente==1
    assert historico(fabrica)[0][1]==12000


def test_troca_so_filial_com_pagamento(fabrica,monkeypatch):
    from faeg_app import vinculos
    pagar(fabrica,"PIX-A")
    with fabrica.begin() as db:
        db.add(Local(nome_local="Filial nova",cidade="Gama",uf="MG",id_cliente=1))
    core,f=abrir_ficha(fabrica,monkeypatch)
    with fabrica() as db:
        vinculos.atualizar_local(f,"rota_destino",core._dados_local(db.get(Local,3)))
    from faeg_app import rotas
    assert rotas.decidir(f,rotas.DESTINO,rotas.estado(f,rotas.DESTINO)["revisao"],"usar")
    core.salvar_viagem_completa(1,[])
    assert core.st.toast.called,core.st.mock_calls
    with fabrica() as db:
        x=db.get(Viagem,1)
        assert x.id_local_entrega==3 and x.financeiro_frete.id_cliente==1 and x.rota_destino=="Gama/MG"
        assert len(x.recebimentos)==1


def test_reducao_com_conferencia_e_historico_novo(fabrica,monkeypatch):
    core,f=abrir_ficha(fabrica,monkeypatch)
    pagar(fabrica,"PIX-A")
    f["valor_negociado"]=80
    core.salvar_viagem_completa(1,[])
    assert "40,00" in str(core.st.warning.call_args)
    with fabrica() as db:
        assert db.get(FreteFinanceiro,1).valor_negociado_total == 500
    f["valor_negociado"]=320
    core.salvar_viagem_completa(1,[])
    proposta=core.st.session_state["_rever_contrato"][0]
    pagar(fabrica,"PIX-B",historico(fabrica))
    core.salvar_viagem_completa(1,[],confirmacao=proposta)
    nova=core.st.session_state["_rever_contrato"][0]
    assert nova!=proposta and not core.st.toast.called
    core.salvar_viagem_completa(1,[],confirmacao=nova)
    with fabrica() as db:
        assert db.get(FreteFinanceiro,1).valor_negociado_total == 320
    assert core.situacao_financeira_por_recebimentos(80,120)=="Excedente a conferir"


def test_cancelar_exige_motivo_e_nova_revisao(fabrica,monkeypatch):
    core,f=abrir_ficha(fabrica,monkeypatch)
    f["status_viagem"]="Cancelada"
    core.salvar_viagem_completa(1,[])
    assert "motivo" in str(core.st.warning.call_args)
    f["motivo_cancelamento"]="Solicitação do cliente fictício"
    core.salvar_viagem_completa(1,[])
    proposta=core.st.session_state["_rever_contrato"][0]
    pagar(fabrica,"PIX-APOS")
    core.salvar_viagem_completa(1,[],confirmacao=proposta)
    assert not core.st.toast.called
    core.salvar_viagem_completa(1,[],confirmacao=core.st.session_state["_rever_contrato"][0])
    assert core.st.toast.called
    with fabrica() as db:
        v=db.get(Viagem,1)
        assert v.status_viagem=="Cancelada" and v.motivo_cancelamento==f["motivo_cancelamento"]
    with pytest.raises(g.Conflito,match="cancelada"):
        pagar(fabrica,"PIX-B",historico(fabrica))
    assert len(historico(fabrica))==1


def test_cancelamento_e_pagamento_concorrentes(fabrica,monkeypatch):
    core,f=abrir_ficha(fabrica,monkeypatch)
    f.update(status_viagem="Cancelada",motivo_cancelamento="Teste de disputa")
    core.salvar_viagem_completa(1,[])
    proposta=core.st.session_state["_rever_contrato"][0]
    barreira=Barrier(2)
    def gravar(i):
        barreira.wait(timeout=10)
        if i:
            core.salvar_viagem_completa(1,[],confirmacao=proposta)
            return core.st.toast.called
        try:
            pagar(fabrica,"DISPUTA")
            return True
        except g.Conflito:
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(gravar, range(2)))==1
    with fabrica() as db:
        v=db.get(Viagem,1)
        assert (v.status_viagem=="Cancelada") != bool(v.recebimentos)


def test_cancelada_preserva_caixa_custos_e_excel(fabrica,monkeypatch):
    from faeg_app import reporting
    pagar(fabrica,"COMPROVANTE")
    with fabrica.begin() as db:
        v=db.get(Viagem,1)
        v.status_viagem="Cancelada"
        v.motivo_cancelamento="Exemplo de conferência"
        v.tipo_viagem="Ciclo"
        registrar_despesa(db,"Frete",1,dict(tipo_despesa="Pedágio",quantidade=1,valor_unitario=15,
                          valor_total=15,data_despesa=DIA,descricao_detalhe="Exemplo",id_fornecedor=None))
    core,f=abrir_ficha(fabrica,monkeypatch)
    monkeypatch.setattr(reporting,"SessionLocal",fabrica)
    viagens,desp=core.carregar_todas_viagens_consulta()
    x=viagens[0]
    assert (x["receita_base"],x["saldo_a_receber"],x["total_recebido"],x["total_despesas"])==(0,0,120,15)
    ciclo=consolidar_ciclos(viagens,[])[0]
    assert ciclo["saldo_a_receber"]==ciclo["valor_negociado_total"]==0
    assert ciclo["total_recebido"]==120 and ciclo["despesas_total"]==15
    book=openpyxl.load_workbook(BytesIO(reporting.gerar_excel_base_completa(
        viagens,desp,[],[],[],[],[],recebimentos=core.carregar_todos_recebimentos())),data_only=True)
    for aba in ("Viagens_e_Ciclos","Cancelados_Conferencia"):
        cab,linha=list(book[aba].values)
        row=dict(zip(cab,linha))
        assert row["Saldo a Receber (R$)"]==0 and row["Recebido de Fato (R$)"]==120
        assert row["Motivo do cancelamento"]=="Exemplo de conferência"
    book.close()
    f.update(status_viagem="Planejada")
    core.salvar_viagem_completa(1,[])
    assert not core.st.toast.called
    g.limpar_consultas()


def test_pix_dividido_pela_interface(fabrica,monkeypatch):
    outro(fabrica)
    app=tela_recebimentos(fabrica,monkeypatch)
    next(w for w in app.number_input if w.key.endswith("_pix_total")).set_value(120.)
    _enviar_pix(app,70.,"PG-TESTE")
    assert not parcelas(fabrica)
    next(w for w in app.checkbox if w.key.endswith("_pix")).check()
    _enviar_pix(app,70.,"PG-TESTE")
    assert parcelas(fabrica)[0][3:] == (7000,12000)
    g.limpar_consultas()
