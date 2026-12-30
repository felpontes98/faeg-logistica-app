"""Agenda, período e privacidade dos relatórios. Somente fretes fictícios."""
from datetime import date, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader

from database.models import FreteFinanceiro, Viagem
from faeg_app import comprovantes, core, gravacao
from faeg_app.agenda_recebimentos import montar_agenda
from faeg_app.exportacao_selecao import excel_agenda, excel_selecao, pdf_agenda
from faeg_app.filtros import FiltrosPainel, Periodo, intervalos
from tests.test_controles_financeiros import outro
from tests.test_gravacao import DIA, fabrica
from tests.test_recebimento_conjunto import gravar, lista, pdf

ANTES = DIA - timedelta(days=1)
DEPOIS = DIA + timedelta(days=1)


def viagem(pagamentos=(), **mudancas):
    v = dict(id_viagem=1, codigo_viagem="V1", id_frete="F1", id_cliente=1, cliente="Amostra",
             status="Concluída", tipo_viagem="Individual", receita_base=500, valor_adiantamento=200,
             valor_saldo=300, data_prevista_adiantamento=ANTES, data_prevista_saldo=DEPOIS,
             recebimentos_ativos=[dict(parcela=t, valor=p) for t, p in pagamentos],
             saldo_a_receber=round(500 - sum(p for _, p in pagamentos), 2))
    return {**v, **mudancas}


@pytest.mark.parametrize("pagamentos,esperado", [
    ([], [("Vencido", 20000), ("A vencer", 30000)]),
    ([("Adiantamento", 199.99)], [("Vencido", 1), ("A vencer", 30000)]),
    ([("Saldo", 300)], [("Vencido", 20000)]),
    ([("Adiantamento", 200), ("Pagamento Parcial", 20)], [("A vencer", 28000)]),
    ([("Pagamento Parcial", 50)], [("Conferir parcela", 45000)]),
    ([("Outros", 100), ("Saldo", 100)], [("Conferir parcela", 30000)]),
    ([("Adiantamento", 200), ("Saldo", 300)], []),
    ([("Saldo", 500.01)], []),
])
def test_baixa_sem_repetir_saldo(pagamentos, esperado):
    frete = viagem(pagamentos)
    linhas = montar_agenda([frete], DIA)
    assert [(p.situacao, p.aberto) for p in linhas] == esperado
    assert sum(p.aberto for p in linhas) == max(0, round(frete["saldo_a_receber"] * 100))
    assert all(p.vencimento is None for p in linhas if p.situacao == "Conferir parcela")


@pytest.mark.parametrize("dados", [
    dict(status="Cancelada"), dict(financeiro_legado_ambiguo=True),
    dict(saldo_a_receber=None), dict(excedente_recebido=1),
])
def test_fora_da_cobranca(dados):
    assert not montar_agenda([viagem(**dados)], DIA)


def test_sem_previsao_divergencia_e_vencimento_unico():
    fretes = [
        viagem(valor_adiantamento=0, valor_saldo=0),
        viagem(valor_adiantamento=1),
        viagem([("Pagamento Parcial", 55)], data_prevista_adiantamento=DIA, data_prevista_saldo=DIA),
        viagem([("Saldo", 300)], data_prevista_adiantamento=None),
    ]
    assert [(x.situacao, x.aberto) for x in montar_agenda(fretes, DIA)] == [
        ("Vence hoje", 44500), ("Sem data", 50000), ("Conferir parcela", 50000), ("Sem data", 20000)]


@pytest.mark.parametrize("campo", ["data_operacao", "data_coleta", "data_entrega", "vencimento"])
def test_limites_inclusivos_e_sem_data(campo):
    p = Periodo(campo, ANTES, DIA)
    assert [p.inclui({campo: d}) for d in (ANTES, DIA, DEPOIS, None)] == [True, True, False, False]
    assert not p.inclui({})
    assert Periodo(campo).inclui({})
    assert Periodo(campo, sem_data=True).inclui({})
    assert not Periodo(campo, sem_data=True).inclui({campo: DIA})


@pytest.mark.parametrize("args", [
    ("data_operacao", DIA, ANTES), ("data_operacao", None, DIA),
    ("data_entrega", DIA, None), ("data_criacao", DIA, DIA), ("vencimento", DIA, DIA, True),
])
def test_periodo_invalido_nao_amplia_selecao(args):
    with pytest.raises(ValueError):
        Periodo(*args)


def test_virada_de_mes_ano_e_fevereiro_bissexto():
    assert intervalos(DIA)["Mês anterior"] == (date(2026, 12, 1), date(2026, 12, 31))
    assert intervalos(date(2028, 2, 29))["Este mês"] == (date(2028, 2, 1), date(2028, 2, 29))
    assert intervalos(DIA)["Últimos 30 dias"] == (DIA - timedelta(days=29), DIA)
    assert intervalos(DIA)["Próximos 7 dias (inclui hoje)"] == (DIA, DIA + timedelta(days=6))


def test_cliente_periodo_e_despesa_por_id_mesmo_com_codigo_repetido():
    viagens = [viagem(id_viagem=i, id_cliente=c, data_operacao=d)
               for i, c, d in [(1, 1, DIA), (2, 2, DIA), (3, 1, ANTES)]]
    gastos = [{"_id_viagem": i, "Código Viagem": "V1"} for i in (1, 2, 3)]
    gastos.append({"_id_viagem": 1, "Código Viagem": "V1", "Situação": "Cancelada"})
    filtro = FiltrosPainel(cliente=1, periodo=Periodo("data_operacao", DIA, DIA))
    assert filtro.selecionar(viagens, gastos) == ([viagens[0]], [gastos[0]])
    assert "04/01/2027 a 04/01/2027" in filtro.descricao


def test_pdf_muitas_paginas_excel_datas_e_formulas():
    itens = montar_agenda([viagem(id_viagem=i, cliente="Amostra " * 18,
                                 codigo_viagem=f"TESTE{i:04d}", id_frete="=2+2",
                                 valor_saldo=500, valor_adiantamento=0) for i in range(100)], DIA)
    arquivo = PdfReader(BytesIO(pdf_agenda(itens, "Seleção fictícia")))
    textos = [p.extract_text() for p in arquivo.pages]
    assert len(textos) > 1
    assert all("Seleção fictícia" in p and "50.000,00" in p for p in textos)
    assert all(" ".join(textos).count(p.codigo) == 1 for p in itens)
    livro = load_workbook(BytesIO(excel_agenda(itens, "Seleção fictícia")))
    assert livro.sheetnames == ["Resumo", "Agenda"]
    assert livro["Agenda"].max_row == 101
    assert livro["Agenda"]["A2"].value.date() == DEPOIS
    assert livro["Agenda"]["C2"].value == 500
    assert livro["Agenda"]["F2"].data_type == "s"
    assert livro["Agenda"]["F2"].value == "=2+2"
    assert livro["Agenda"].auto_filter.ref == "A1:G101"


@pytest.mark.parametrize("funcao", [excel_selecao, excel_agenda, pdf_agenda])
def test_sem_dados_nao_exporta_base(funcao):
    with pytest.raises(ValueError):
        funcao(*([[], [], "Teste"] if funcao == excel_selecao else [[], "Teste"]))


def test_pix_compartilhado_exporta_so_parte_filtrada(fabrica, monkeypatch):
    outro(fabrica)
    with fabrica.begin() as db:
        for i, quando in ((1, DIA), (2, ANTES)):
            db.get(Viagem, i).data_operacao = quando
            fin = db.get(FreteFinanceiro, i)
            fin.valor_saldo = 500
            fin.data_prevista_saldo = DIA
    gravar(fabrica, lista(fabrica), {1: 30000, 2: 20000}, ref="PIX-CONJUNTO",
           anexo=comprovantes.validar("teste.pdf", pdf()))
    monkeypatch.setattr(core, "SessionLocal", fabrica)
    gravacao.limpar_consultas()
    try:
        viagens, despesas = core.carregar_todas_viagens_consulta()
        itens = montar_agenda(viagens, DIA)
        assert {p.id_viagem: p.aberto for p in itens} == {1: 20000, 2: 30000}
        filtro = FiltrosPainel(periodo=Periodo("data_operacao", DIA, DIA))
        selecionadas, _ = filtro.selecionar(viagens, despesas)
        livro = load_workbook(BytesIO(excel_selecao(selecionadas, despesas, filtro.descricao)))
        assert livro.sheetnames == ["Resumo", "Fretes", "Recebimentos"]
        assert livro["Fretes"].max_row == livro["Recebimentos"].max_row == 2
        assert livro["Recebimentos"]["D2"].value == 300
        cabecalho, linha = livro["Fretes"].values
        frete = dict(zip(cabecalho, linha))
        assert frete["Recebido (R$)"] == 300
        assert frete["Aberto (R$)"] == 200
        valores = [str(c.value) for aba in livro for linha in aba for c in linha]
        assert not {"PIX-CONJUNTO", "V2", "FV2", "teste.pdf"}.intersection(valores)
    finally:
        gravacao.limpar_consultas()
