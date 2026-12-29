"""P02 e A03. Só dados sintéticos, sem Streamlit ou persistência."""
from copy import deepcopy
from datetime import date, time, timedelta
from types import SimpleNamespace

import pytest

from faeg_app import agenda


DIA = date(2027, 1, 14)
AMANHA = DIA + timedelta(days=1)
P5 = {"id_local": 32, "restricao_horario": "Entrada apenas até 13:00"}


def ficha(**mudancas):
    f = dict(cli_id=1, col_id=21, ent_id=32, tipo_viagem="Individual", km_rota=120,
             valor_negociado=1000, rota_origem="Beta/SP", rota_destino="Zeta/MG",
             data_coleta=DIA, hora_plan_col=time(8, 30), hora_real_col=None,
             data_entrega=AMANHA, hora_plan_ent=time(14, 30), hora_real_ent=None,
             janela_entrega_inicio=time(14), janela_entrega_fim=time(16))
    return {**f, **mudancas}


def bloqueios(form):
    return {a.codigo for a in agenda.validar(form) if a.bloqueia}


@pytest.mark.parametrize("tipo", ["Individual", "Ciclo"])
def test_p02_troca_de_filial_e_retorno_sem_mutacao(tipo):
    f = ficha(tipo_viagem=tipo)
    antes = deepcopy(f)
    outra = dict(id_local=31, restricao_horario="das 8h às 17h")
    avisos = agenda.conferir_locais(f, [outra, P5])
    assert [a.codigo for a in avisos] == ["sem_intersecao", "portaria_plan"]
    assert all(a.etapa == 6 and not a.bloqueia and "13:00" in a.texto for a in avisos)
    assert "14:00" in avisos[0].texto and "16:00" in avisos[0].texto and "14:30" in avisos[1].texto
    assert not agenda.conferir_locais(dict(f, ent_id=31), [P5, outra])
    assert f == antes


@pytest.mark.parametrize("restricao", ["até 13h", "ATÉ AS 13:00", "Entrada apenas até 13:00",
                                        "Recebimento até às 13h00", "Portaria até 13:00."])
@pytest.mark.parametrize("hora,conflito", [(time(12, 59), False), (time(13), False), (time(13, 0, 1), True)])
def test_p02_limite_inclusivo(restricao, hora, conflito):
    f = ficha(janela_entrega_inicio=None, janela_entrega_fim=None, hora_plan_ent=hora)
    avisos = agenda.validar(f, entrega={"restricao_horario": restricao})
    assert [a.codigo for a in avisos] == (["portaria_plan"] if conflito else [])


@pytest.mark.parametrize("texto", ["08:00 às 17:00", "  DAS 8h   às 17h ", "08h00–17h00", "8:00-17:00",
                                   "Recebimento das 08:00 às 17:00", "08:00 a 17:00"])
def test_p02_faixas_diarias(texto):
    assert agenda.interpretar(texto) == agenda.Expediente(time(8), time(17))


@pytest.mark.parametrize("texto", ["Horário Comercial", "sábados até 13h", "até 25:00", "13:60 às 14:00",
                                   "08h às 12h e 14h às 18h", "22h às 06h", "agendar", "após o almoço"])
def test_p02_nao_inventar_limites(texto):
    avisos = agenda.validar(ficha(), entrega=dict(restricao_horario=texto))
    assert len(avisos) == 1 and avisos[0].codigo == "conferir_portaria" and not avisos[0].bloqueia


@pytest.mark.parametrize("texto", [None, "", "Sem restrição", "Não há restrição", "24 horas"])
def test_p02_sem_restricao(texto):
    assert not agenda.validar(ficha(), entrega=dict(restricao_horario=texto))


@pytest.mark.parametrize("faixa,codigos", [
    ("14h às 16h", set()), ("até 14h", {"parcial", "portaria_plan"}),
    ("até 15h", {"parcial"}), ("a partir das 15h", {"parcial", "portaria_plan"}),
    ("a partir de 16h30", {"sem_intersecao", "portaria_plan"}),
    ("14:15 às 14:45", {"parcial"}), ("até 13h", {"sem_intersecao", "portaria_plan"}),
])
def test_p02_intersecao(faixa, codigos):
    assert {a.codigo for a in agenda.validar(ficha(), entrega=dict(restricao_horario=faixa))} == codigos


@pytest.mark.parametrize("valor,fora", [(time(13, 59), True), (time(14), False), (time(16), False),
                                         (time(16, 1), True), (time(0), True), (None, False)])
def test_p02_horas_reais_nao_sao_corrigidas(valor, fora):
    f = ficha(hora_real_ent=valor)
    avisos = agenda.validar(f)
    assert [a.codigo for a in avisos] == (["janela_real"] if fora else [])
    assert not bloqueios(f) and f["hora_real_ent"] == valor


@pytest.mark.parametrize("inicio,fim,erro", [(time(14), None, "incompleta"), (None, time(16), "incompleta"),
                                            (time(16), time(14), "intervalo"), (time(14), time(14), "intervalo"),
                                            (time(23), time(1), "intervalo"), (None, None, None),
                                            (time(0), time(1), None)])
def test_p02_integridade_da_janela(inicio, fim, erro):
    f = ficha(janela_entrega_inicio=inicio, janela_entrega_fim=fim)
    assert bloqueios(f) == ({erro} if erro else set())


def test_p02_sem_previsao_ainda_compara_janela_e_portaria():
    avisos = agenda.validar(ficha(hora_plan_ent=None), entrega=P5)
    assert [a.codigo for a in avisos] == ["sem_intersecao"]


def test_p02_coleta_independente_e_hora_real():
    avisos = agenda.validar(ficha(hora_real_col=time(10)), coleta=dict(restricao_horario="09h às 09h45"))
    assert [a.codigo for a in avisos] == ["portaria_plan", "portaria_real"]
    assert all(a.etapa == 5 and not a.bloqueia for a in avisos)


def test_p02_janela_antes_da_coleta():
    f = ficha(data_entrega=DIA, hora_plan_col=time(17), hora_plan_ent=None)
    assert [a.codigo for a in agenda.validar(f)] == ["janela_antes"]


@pytest.mark.parametrize("tipo", ["plan", "real"])
@pytest.mark.parametrize("d1,h1,d2,h2,erro", [
    (DIA, time(15), DIA, time(14), "ordem"), (DIA, time(15), AMANHA, time(14), None),
    (DIA, time(23, 59), AMANHA, time(0), None), (DIA, time(23, 59), DIA, time(0), "ordem"),
    (DIA, time(15), DIA, time(15), None), (DIA, time(15), None, time(14), None),
    (None, time(15), DIA, time(14), None), (DIA, time(15), DIA, None, None),
    (DIA, None, DIA, time(14), None), (AMANHA, None, DIA, None, "datas"),
    (DIA, time(0, 0, 1), DIA, time(0), "ordem")])
def test_a03_compara_pares_do_mesmo_tipo(tipo, d1, h1, d2, h2, erro):
    f = dict(data_coleta=d1, data_entrega=d2)
    f[f"hora_{tipo}_col"], f[f"hora_{tipo}_ent"] = h1, h2
    codigo = f"ordem_{tipo}" if erro == "ordem" else erro
    assert bloqueios(f) == ({codigo} if erro else set())


def test_a03_independencia_de_real_e_planejado():
    f = ficha(data_entrega=DIA, hora_plan_col=time(15), hora_real_ent=time(14), hora_plan_ent=None)
    assert not bloqueios(f)
    f.update(hora_plan_ent=time(13), hora_real_col=time(16))
    assert bloqueios(f) == {"ordem_plan", "ordem_real"}
    f.update(hora_plan_ent=time(15, 1))
    assert bloqueios(f) == {"ordem_real"}


def test_a03_ausencias_preservadas_na_abertura():
    antigo = SimpleNamespace(data_coleta=None, data_entrega=None)
    assert all(v is None for v in agenda.carregar(antigo).values())
    assert all(v is None for v in agenda.carregar().values())
    assert not agenda.validar(agenda.carregar(antigo))


def test_a03_uma_hora_sem_data_nao_inventa_dia():
    f = {"hora_plan_ent": time(0)}
    assert [(a.codigo, a.etapa, a.bloqueia) for a in agenda.validar(f)] == [("sem_data", 6, False)]
    assert f == {"hora_plan_ent": time(0)}


def test_frete_de_ida_e_volta_sem_campos_cruzados():
    f = ficha(hora_real_col=time(8, 33), hora_real_ent=time(14, 43))
    viagem = SimpleNamespace(**agenda.para_viagem(f))
    assert agenda.carregar(viagem) == {k: f[k] for k in agenda.ATRIBUTOS}
