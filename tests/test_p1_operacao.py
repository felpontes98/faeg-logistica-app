"""P1 · dados fictícios. Nenhuma dependência de login, rede ou banco da instalação."""
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from io import BytesIO

import pytest
from openpyxl import load_workbook
from pypdf import PdfReader
from streamlit.testing.v1 import AppTest

from database.models import Local, RecebimentoConjunto, RecebimentoFrete, Viagem, ViagemDespesa
from faeg_app import caixa, core, escala, gravacao, modelos_frete, planejamento, simulador as sim, vinculos
from faeg_app.filtros import Periodo
from tests.test_controles_financeiros import outro, pix
from tests.test_gravacao import DIA, fabrica
from tests.test_recebimento_conjunto import gravar, lista
from tests.test_recuperacao_painel import tela


def _saida(i, **valores):
    return dict(dict(id_saida=i, id_ciclo=1, id_motorista=1, id_veiculo=2, descricao="Teste",
                     data_inicio=DIA, data_fim=None, odometro_final=None, odometro_inicial=0), **valores)


def _viagem(i, **valores):
    return dict(dict(id_viagem=i, codigo_viagem=f"V{i}", id_ciclo=1, status="Planejada", id_saida_coleta=1),
                **valores)


def test_saida_compartilhada_duas_sobreposicoes_um_aviso():
    pendencias = escala.conferir([_viagem(1), _viagem(2)], [_saida(1), _saida(1), _saida(2)],
                                 datetime.combine(DIA, time(8)))
    assert [len(x) for x in pendencias.values()] == [2, 1, 4, 0]
    texto = pendencias["Escalas a conferir"][0][2]
    assert "motorista" in texto and "veículo" in texto


def test_futuro_cancelado_e_realizado():
    itens = [_viagem(1, status="Cancelada"), _viagem(2, entregue=True), _viagem(3, status="Em Transporte")]
    saidas = [_saida(1, data_fim=DIA, odometro_final=25), _saida(2, data_inicio=DIA + timedelta(days=1))]
    resultado = escala.conferir(itens, saidas, datetime.combine(DIA, time(10)))
    assert [len(x) for x in resultado.values()] == [0, 0, 1, 0]
    assert resultado["Paradas sem data"][0][:2] == (3, 6)


@pytest.mark.parametrize("hora,alerta", [(9, False), (10, True), (12, True)])
def test_janela_de_entrega(hora, alerta):
    v = _viagem(1, coletado=True, data_entrega=DIA, janela_inicio=time(9), janela_fim=time(11))
    assert bool(escala.conferir([v], [], datetime.combine(DIA, time(hora)))["Janelas em risco"]) == alerta


def _caixa(abrir, inicio=None, fim=None, cliente=None):
    with abrir() as db:
        return caixa.movimentos(caixa.consultar(db), Periodo("movimento", inicio, fim), cliente)


def test_caixa_entre_anos_rateio_cancelamento_e_exportacao(fabrica):
    outro(fabrica)
    dezembro = date(2026, 12, 31)
    with fabrica.begin() as db:
        for v in db.query(Viagem):
            v.data_operacao = dezembro
    gravar(fabrica, lista(fabrica), {1: 30000, 2: 20000})
    assert not _caixa(fabrica, dezembro, dezembro)
    itens = _caixa(fabrica, DIA, DIA)
    assert len(itens) == 1 and caixa.totais(itens) == (50000, 0, 50000)
    assert "300,00" in itens[0].composicao and "200,00" in itens[0].composicao
    assert not _caixa(fabrica, DIA, DIA, 2)
    outra = DIA + timedelta(days=31)
    with fabrica.begin() as db:
        db.get(Viagem, 1).status_viagem = "Cancelada"
    assert caixa.totais(_caixa(fabrica)) == (50000, 0, 50000)
    with fabrica.begin() as db:
        for r in db.query(RecebimentoFrete):
            r.cancelado, r.data_cancelamento = True, outra
    assert caixa.totais(_caixa(fabrica, DIA, DIA)) == (50000, 0, 50000)
    assert caixa.totais(_caixa(fabrica, outra, outra)) == (0, 50000, -50000)
    itens = _caixa(fabrica)
    assert caixa.totais(itens) == (50000, 50000, 0)
    planilha = load_workbook(BytesIO(caixa.excel(itens, "=Teste")))
    assert planilha["Resumo"]["B2"].data_type == "s"
    assert [planilha["Resumo"][f"B{i}"].value for i in (3, 4, 5)] == [500, 500, 0]
    assert planilha["Caixa"].max_row == 3
    texto = PdfReader(BytesIO(caixa.pdf(itens, "Período fictício"))).pages[0].extract_text()
    for token in ("500,00", "300,00", "200,00", "Cancelamento", "R$ 0,00"):
        assert token in texto


def test_caixa_divergente_nao_confirma(fabrica):
    outro(fabrica)
    grupo = gravar(fabrica, lista(fabrica), {1: 30000, 2: 20000})
    with fabrica.begin() as db:
        db.get(RecebimentoConjunto, grupo).valor_total = 999
    itens = _caixa(fabrica)
    assert itens[0].alerta and caixa.totais(itens) == (0, 0, 0)


def test_rateio_pix_legado_sem_cabecalho(fabrica):
    outro(fabrica)
    with fabrica.begin() as db:
        for i, valor in [(1, 300), (2, 200)]:
            db.add(RecebimentoFrete(id_viagem=i, forma_pagamento="Pix", tipo_parcela="Saldo",
                                    referencia="Pix F" if i == 1 else " pixf ", valor_recebido=valor,
                                    total_comprovante_pix=500, data_recebimento=DIA))
    itens = _caixa(fabrica)
    assert len(itens) == 1 and caixa.totais(itens) == (50000, 0, 50000)


def test_pagamentos_independentes_e_caixa_na_tela(fabrica, monkeypatch):
    from faeg_app import relatorios_ui
    outro(fabrica)
    pix(fabrica, 1, 100, ref="um")
    pix(fabrica, 2, 100, ref="dois")
    assert len(_caixa(fabrica)) == 2
    monkeypatch.setattr(relatorios_ui, "abrir_teste", fabrica, raising=False)
    app = AppTest.from_string("""
from faeg_app.relatorios_ui import exibir_caixa, abrir_teste
from datetime import date
exibir_caixa(date(2027,1,5), abrir_teste)
""").run(timeout=10)
    assert not app.exception and len(app.dataframe[0].value) == 2
    assert len(app.get("download_button")) == 2


def test_modelo_limpo_e_revalidacao(fabrica, tela):
    with fabrica.begin() as db:
        v = db.get(Viagem, 1)
        v.tipo_material, v.peso_bruto_kg, v.volume_m3 = "Bobinas", 80, 2
        v.nfe_carga, v.data_operacao, v.odometro_inicial = "NF teste", DIA, 200
        v.data_coleta, v.data_entrega, v.hora_real_coleta = DIA, DIA, time(10)
        v.execucao_coleta = "propria"
    estado = tela.session_state
    core.pedir_modelo(1)
    core.preparar_modelo()
    core.carregar_estado_viagem(0, [{"codigo_viagem": "V1", "id_viagem": 1}])
    _, _, cli, locais, _, _ = core.carregar_listas_base()
    form = estado["form_data"]
    modelos_frete.preencher(form, estado["_modelo_lido"], cli, locais)
    assert form["tipo_material"] == "Bobinas" and form["cli_id"] == 1 and form["ent_id"] == 2
    assert form["id_viagem_label"] != "V1" and form["rota_destino"] == "Beta/MG"
    assert not any(form[k] for k in ("nfe", "col_id", "execucao_coleta", "rota_origem", "data_coleta",
                                    "data_entrega", "valor_negociado", "odo_ini", "saida_coleta_ref", "mot_id", "vei_id"))
    assert not estado["despesas_temp"] and not estado["saidas_provisorias"] and core.ha_edicao(estado)
    vinculos.renovar_contexto(form)
    assert vinculos.escolher(form, locais, form["_contexto_coleta"], form["_modelo_coleta"])
    assert form["col_id"] == 1 and form["rota_origem"] == "Alfa/SP" and not form["execucao_coleta"]
    core.pedir_modelo(1)
    assert "_pedir_modelo" not in estado
    with fabrica() as db:
        assert db.query(Viagem).count() == 1 and db.get(Viagem, 1).nfe_carga == "NF teste"


@pytest.mark.parametrize("mudanca", ["cliente", "local", "contratante", "cancelada"])
def test_modelo_rejeita_dados_antigos(fabrica, tela, mudanca):
    with fabrica() as db:
        if mudanca == "cancelada":
            db.get(Viagem, 1).status_viagem = "Cancelada"
            with pytest.raises(ValueError):
                modelos_frete.ler_modelo(db, 1)
            return
        m = modelos_frete.ler_modelo(db, 1)
    _, _, clientes, locais, _, _ = core.carregar_listas_base()
    if mudanca == "local":
        locais[0]["cidade"] = "Outro endereço"
    if mudanca == "contratante":
        form = tela.session_state["form_data"]
        modelos_frete.preencher(form, m, clientes, locais)
        vinculos.trocar_cliente(form, 22)
        assert "_modelo_coleta" not in form and not form["col_id"]
        return
    with pytest.raises(ValueError):
        modelos_frete.preencher({}, m, [] if mudanca == "cliente" else clientes, locais)


def test_locais_distintos_com_mesmo_nome():
    l = dict(nome_local="Base", endereco_completo="Rua das Flores", cidade="Alfa", uf="SP")
    assert core.formatar_rotulo_local(dict(l, id_local=8), {}) != core.formatar_rotulo_local(dict(l, id_local=9), {})
    assert "número" in " ".join(modelos_frete.revisar_local(l))


def exemplo(kg=200, prazo=10, m3=1):
    def h(hora, minuto=0):
        return datetime.combine(DIA, time(hora, minuto))
    a = sim.Parada("A", False, 500, 2, 0, limite=h(10, 15))
    b = sim.Parada("B", True, kg, m3, 0)
    c = replace(b, coleta=False, limite=h(prazo, 45 if prazo == 10 else 0))
    p = sim.Parametros(h(8), 800, 4, 8, 6.40, .40, 30, True)
    t = {("Partida", a.chave): sim.Trecho(80, 95), (a.chave, "Retorno"): sim.Trecho(40, 70),
         ("Partida", b.chave): sim.Trecho(40, 50), (b.chave, a.chave): sim.Trecho(45, 65),
         (a.chave, c.chave): sim.Trecho(25, 40, 6), (c.chave, "Retorno"): sim.Trecho(30, 70),
         (b.chave, c.chave): sim.Trecho(30, 52), (c.chave, a.chave): sim.Trecho(42, 28, 18),
         (a.chave, b.chave): sim.Trecho(38, 33, 10)}
    return a, b, c, p, t


def test_exemplo_da_f03_e_prazo_antecipado():
    a, b, c, p, t = exemplo()
    base, opcoes, recusas = sim.comparar([a], [b, c], t, p, [a])
    assert base.km == 120 and base.fim.time() == time(10, 45)
    assert [(x.km, x.custo - base.custo) for x in opcoes] == [(140, 6000), (152, 7390)]
    assert "15 min" in recusas[0][1]
    c = replace(c, limite=datetime.combine(DIA, time(10)))
    _, opcoes, _ = sim.comparar([a], [b, c], t, p, [a])
    assert len(opcoes) == 1 and opcoes[0].km == 152 and opcoes[0].ordem[1] == c.chave


@pytest.mark.parametrize("kg,volume,erro", [(325, 1, "25 kg"), (200, 3, "1 m³")])
def test_excesso_trecho_e_descarga_antes_da_coleta(kg, volume, erro):
    a, b, c, p, t = exemplo(kg, 11, volume)
    base, opcoes, recusas = sim.comparar([a], [b, c], t, p, [a])
    assert len(recusas) == 2 and all(erro in r[1] for r in recusas)
    assert len(opcoes) == 1 and opcoes[0].km == 178 and opcoes[0].custo - base.custo == 12210
    assert opcoes[0].fim.time() == time(12, 10)
    assert opcoes[0].vazio == 68  # busca após descarregar A e retorno sem carga
    t[c.chave, "Retorno"] = sim.Trecho(30, 65)
    _, alternativa, _ = sim.comparar([a], [b, c], t, p, [a])
    assert alternativa[0].custo - base.custo == 11960
    assert alternativa[0].fim.time() == time(12, 5)


def test_trava_sem_retorno_e_ordem():
    a, b, c, p, t = exemplo(prazo=11)
    p = replace(p, retorno=False)
    _, opcoes, _ = sim.comparar([a], [b, c], t, p, [a], travadas=1)
    assert [x.km for x in opcoes] == [148]
    with pytest.raises(ValueError, match="Entrega sem coleta"):
        sim.simular([a], t, p)


def test_espera_servico_e_mudanca_de_dia():
    a, b, c, p, t = exemplo()
    p = replace(p, partida=datetime.combine(DIA, time(23)), retorno=False)
    c = replace(c, inicio=p.partida + timedelta(hours=3), limite=None, minutos=10)
    via = sim.simular([b, c], t, p)
    assert via.espera == 78 and via.fim == p.partida + timedelta(minutes=190)
    assert via.km == 70 and via.vazio == 40


@pytest.mark.parametrize("dado", ["consumo", "trecho", "volume"])
def test_sem_dados_nao_simula(dado):
    _, b, c, p, t = exemplo()
    if dado == "consumo":
        p = replace(p, rendimento=0)
    if dado == "trecho":
        t.pop((b.chave, c.chave))
    if dado == "volume":
        p = replace(p, volume=0)
    with pytest.raises(ValueError):
        sim.simular([b, c], t, p)


def test_restricoes_e_data():
    f = dict(codigo="A", data_entrega=DIA, janela_entrega_inicio=time(8), janela_entrega_fim=time(9))
    args = (datetime.combine(DIA, time(6)), 10, 60, 1)
    with pytest.raises(ValueError):
        planejamento.parada(f, False, {"restricao_horario": "10h às 18h"}, *args)
    with pytest.raises(ValueError):
        planejamento.parada(f, False, {"restricao_horario": "Horário comercial"}, *args)
    parada = planejamento.parada(f, False, {"restricao_horario": "08h30 às 18h"}, *args)
    assert parada.inicio.time() == time(8, 30)

def test_saida_ciclo_considera_somente_essa_saida_e_dados_atuais(fabrica, tela):
    from database.models import SaidaOperacional
    for n in (2, 3, 4):
        outro(fabrica, numero=n)
    with fabrica.begin() as db:
        for i in (1, 2):
            db.add(SaidaOperacional(id_ciclo=1, id_veiculo=1, id_motorista=1,
                                    descricao=f"Fictícia {i}", data_inicio=DIA, odometro_inicial=130,
                                    odometro_final=250, km_planejado_manual=140))
        db.flush()
        for i in (1, 2, 3, 4):
            v = db.get(Viagem, i)
            v.id_saida_coleta = 2 if i == 3 else 1
            v.status_viagem = {2: "Em Transporte", 4: "Entregue"}.get(i, "Planejada")
            v.peso_bruto_kg, v.volume_m3 = 500, 2
    core.carregar_estado_viagem(1, [])
    locais = core.carregar_listas_base()[3]
    form = tela.session_state["form_data"]
    with fabrica() as db:
        dados = planejamento.ler(db, form, 1, locais)
        assert [v["codigo"] for v in dados["outros"]] == ["V2"]
        assert dados["real"] == 120 and dados["saida"] == 1
        for mudanca in (dict(peso_kg=510), dict(hora_plan_col=time(7)), dict(rota_destino="Gama/MG"),
                        dict(janela_entrega_fim=time(10)), dict(execucao_coleta="terceiros")):
            assert planejamento.ler(db, dict(form, **mudanca), 1, locais)["revisao"] != dados["revisao"]
        db.get(Local, 1).contato_portaria = "ACESSO NOVO"
        db.flush()
        with pytest.raises(ValueError, match="endereço mudou"):
            planejamento.ler(db, form, 1, locais)


def test_frete_ja_embarcado_nao_admite_nova_coleta():
    a, b, c, p, t = exemplo()
    embarcada = replace(b, coleta=False)
    with pytest.raises(ValueError, match="repetida"):
        sim.simular([b, c], t, p, [embarcada])


def test_caixa_sem_data_de_cancelamento_e_recebimento_com_viagem_cancelada(fabrica):
    pix(fabrica, 1, 100)
    with fabrica.begin() as db:
        db.query(RecebimentoFrete).one().cancelado = True
    with fabrica() as db:
        itens = caixa.movimentos(caixa.consultar(db), Periodo("movimento", sem_data=True))
    assert len(itens) == 1 and itens[0].alerta == "Sem data"
    assert caixa.totais(itens) == (0, 0, 0)


def test_caixa_legivel_com_muitas_parcelas():
    m = caixa.Movimento(DIA, "Entrada", "Conjunto #7", "Empresa fictícia", "Pix",
                        tuple(f"V{x} · R$ 10,00" for x in range(1, 130)), 129000, "")
    paginas = PdfReader(BytesIO(caixa.pdf([m], "Longo"))).pages
    assert len(paginas) >= 3 and "V129" in paginas[-1].extract_text()


def test_sem_base_compativel_nao_calcula_diferenca():
    a, b, c, p, t = exemplo()
    del t[("Partida", a.chave)]
    with pytest.raises(ValueError, match="Trecho incompleto"):
        sim.comparar([a], [b, c], t, p, [a])
