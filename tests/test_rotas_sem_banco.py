"""Matriz complementar 1B. Somente fichas fictícias e listas Python."""
from copy import deepcopy
import json

import pytest

from faeg_app import rotas as r, vinculos as v

O, D = r.ORIGEM, r.DESTINO
LOCAIS = {
    i: dict(id_local=i, id_cliente=c, cidade=nome, uf=uf, endereco_completo=f"Rua {i}")
    for i, c, nome, uf in [(11, 1, "Alfa", "SP"), (21, None, "Beta", "SP"),
                           (22, 3, "Delta", "PR"), (31, 1, "Gama", "MG"),
                           (32, 1, "Zeta", "MG"), (41, None, "Lume", "RJ")]
}
FIXOS = dict(mot_id=9, vei_id=8, cli_id=1, valor_negociado=500, id_frete="FV15",
             id_viagem_label="V15", hora_plan_col="08:30", hora_plan_ent="14:00",
             km_rota=310, odo_ini=100, odo_fin=415)


def preparar():
    locais = deepcopy(LOCAIS)
    dados = dict(mot_id={9}, vei_id={8}, cli_id={1, 2, 3}, col_id=locais, ent_id=locais)
    f = dict(FIXOS, ent_id=31)
    v.registrar_coleta(f, locais[11])
    assert not v.revalidar(f, dados) and not r.pendencias(f)
    return f, dados


def trocar(f, campo, local):
    if campo == D:
        v.atualizar_local(f, campo, local)
    elif local:
        v.registrar_coleta(f, local)
    else:
        v.retirar_coleta(f, revisar=False)


def decidir(f, campo, acao):
    return r.decidir(f, campo, r.estado(f, campo)["revisao"], acao)


@pytest.mark.parametrize("campo,novo,esperado", [(D, 32, "Zeta/MG"), (O, 21, "Beta/SP"), (O, 22, "Delta/PR")])
def test_t05_t02_t03_so_muda_a_ponta_escolhida(campo, novo, esperado):
    f, dados = preparar()
    outro = O if campo == D else D
    r.editar(f, outro, "Minha cidade/SC")
    assert decidir(f, outro, "manter")
    antes = deepcopy(f)
    trocar(f, campo, LOCAIS[novo])
    assert not v.revalidar(f, dados) and not r.pendencias(f)
    assert f[campo] == esperado and f[r.VINCULO[campo]] == novo
    assert r.estado(f, outro) == r.estado(antes, outro) and f[outro] == antes[outro]
    assert all(f[k] == antes[k] for k in [*FIXOS, r.VINCULO[outro]])


@pytest.mark.parametrize("campo,novo", [(O, 21), (D, 32)])
@pytest.mark.parametrize("texto", ["igual", "Alterada/RS", "", "   "])
def test_t08_t10_manual_inclusive_igual_e_apagada(campo, novo, texto):
    f, dados = preparar()
    if texto == "igual":
        texto = f[campo]
        assert decidir(f, campo, "proteger")
    else:
        r.editar(f, campo, texto)
    trocar(f, campo, None)
    assert f[campo] == texto and not f[r.VINCULO[campo]] and r.pendencias(f)
    trocar(f, campo, LOCAIS[novo])
    v.revalidar(f, dados)
    assert f[campo] == texto and r.pendencias(f) == [r.ROTULO[campo]]
    if not texto.strip():
        assert not decidir(f, campo, "manter")
    assert decidir(f, campo, "usar")
    assert f[campo] == r.sugestao(LOCAIS[novo])[0] and not r.pendencias(f)
    trocar(f, campo, None)
    assert f[campo] == ""


@pytest.mark.parametrize("campo", [O, D])
@pytest.mark.parametrize("cidade,uf,erro", [(None, "SP", "cidade"), ("Vila", "", "UF"),
                                            ("Vila", "XX", "UF"), ("  ", None, "cidade e UF")])
@pytest.mark.parametrize("manual", [False, True])
def test_t09_cadastro_incompleto(campo, cidade, uf, erro, manual):
    f, dados = preparar()
    if manual:
        r.editar(f, campo, "Manual/BA")
    local = dict(id_local=51, cidade=cidade, uf=uf)
    dados["col_id"][51] = local
    trocar(f, campo, local)
    assert not v.revalidar(f, dados) and f[r.VINCULO[campo]] == 51
    assert f[campo] == ("Manual/BA" if manual else "")
    assert erro in r.estado(f, campo)["pendencia"] and r.pendencias(f)
    assert not decidir(f, campo, "usar") and not decidir(f, campo, "manter")
    trocar(f, campo, dict(local, cidade="  Vila ", uf=" sp "))
    assert r.estado(f, campo)["sugestao"] == "Vila/SP"
    assert f[campo] == ("Manual/BA" if manual else "Vila/SP")


@pytest.mark.parametrize("campo,novo", [(O, 21), (D, 32)])
@pytest.mark.parametrize("acao", ["pendente", "manter", "usar"])
def test_p06_retomar_e_impedir_clique_antigo(campo, novo, acao):
    f, dados = preparar()
    r.editar(f, campo, "Manual/BA")
    trocar(f, campo, LOCAIS[novo])
    rev = r.estado(f, campo)["revisao"]
    if acao != "pendente":
        assert decidir(f, campo, acao)
        assert not r.decidir(f, campo, rev, "usar")
    antes = deepcopy(r.estado(f, campo))
    assert antes["decisao"] == ("" if acao == "pendente" else acao)
    f = json.loads(json.dumps(f))
    v.renovar_contexto(f)
    v.revalidar(f, dados)
    trocar(f, campo, LOCAIS[novo])
    assert antes == r.estado(f, campo)
    assert bool(r.pendencias(f)) == (acao == "pendente")
    assert f[campo] == (r.sugestao(LOCAIS[novo])[0] if acao == "usar" else "Manual/BA")
    trocar(f, campo, dict(LOCAIS[novo], endereco_completo="Rua Nova"))
    assert not r.decidir(f, campo, antes["revisao"], "usar")
    assert bool(r.pendencias(f)) == (acao != "usar")


@pytest.mark.parametrize("campo", [O, D])
def test_t10_mudanca_de_texto_e_retorno_ao_mesmo_id(campo):
    f, dados = preparar()
    r.editar(f, campo, "Vila/SP")
    assert decidir(f, campo, "manter")
    f[campo] = "Vila nova/SP"
    v.revalidar(f, dados)
    assert r.pendencias(f)
    rev = r.estado(f, campo)["revisao"]
    anterior = f[r.VINCULO[campo]]
    trocar(f, campo, LOCAIS[22])
    trocar(f, campo, LOCAIS[anterior])
    assert not r.decidir(f, campo, rev, "usar")
    assert f[campo] == "Vila nova/SP" and r.pendencias(f)


@pytest.mark.parametrize("campo", [O, D])
@pytest.mark.parametrize("avaria", ["id", "ultimo_auto", "manual", "legado"])
def test_na_duvida_nao_apagar(campo, avaria):
    f, _ = preparar()
    if avaria == "legado":
        f.pop("_rotas")
    elif avaria == "manual":
        f[campo] = "Outra/PE"
    else:
        r.estado(f, campo)[avaria] = 99
    texto = f[campo]
    trocar(f, campo, None)
    assert f[campo] == texto and r.estado(f, campo)["modo"] == "manual"


@pytest.mark.parametrize("separador", ["→", "->", " x ", " X "])
def test_a05_resumo_claro_e_prioridade_dos_campos(separador):
    resumo = "Alfa/SP" + separador + "Gama/MG"
    assert r.ler(None, "", resumo) == ("Alfa/SP", "Gama/MG", "")
    assert r.exibir("", "", resumo) == "Alfa/SP → Gama/MG"
    assert r.exibir(None, "Lume/RJ", resumo) == "Origem pendente → Lume/RJ"
    assert r.exibir("Lume/RJ", None, resumo) == "Lume/RJ → Destino pendente"


@pytest.mark.parametrize("resumo", ["Duas cidades", " A -> ", "Alfa x Beta → Gama", "A x B x C",
                                    "Origem pendente → Gama/MG"])
def test_a05_historico_ambiguo(resumo):
    assert r.ler("", "", resumo) == ("", "", resumo)
    assert r.exibir("", "", resumo) == resumo
    f, dados = preparar()
    f["_rota_legada"] = resumo
    v.revalidar(f, dados)
    assert r.pendencias(f) == ["Histórico"] and f["_rota_legada"] == resumo


def test_a05_nao_inferir_pontas_de_viagem_com_resumo_ambiguo():
    f = dict(FIXOS, ent_id=31, _rota_legada="A → B → C")
    v.registrar_coleta(f, LOCAIS[11], salva=True)
    v.atualizar_local(f, D, LOCAIS[31])
    assert f[O] == f[D] == ""
    assert r.pendencias(f) == ["Origem", "Destino", "Histórico"]
    assert decidir(f, O, "usar") and decidir(f, D, "usar")
    assert r.pendencias(f) == ["Histórico"]


@pytest.mark.parametrize("campo", [O, D])
def test_p06_texto_antigo_sem_evidencia_inclusive_igual_ao_cadastro(campo):
    f = dict(FIXOS, ent_id=31, rota_origem="Alfa/SP", rota_destino="Gama/MG")
    anterior = f[campo]
    v.registrar_coleta(f, LOCAIS[11], salva=True)
    v.atualizar_local(f, D, LOCAIS[31])
    assert not r.pendencias(f)
    trocar(f, campo, LOCAIS[22])
    assert f[campo] == anterior and r.pendencias(f) == [r.ROTULO[campo]]


def test_t10_duas_decisoes_independentes():
    f, dados = preparar()
    r.editar(f, O, "Vila/SP")
    r.editar(f, D, "Vale/MG")
    assert r.pendencias(f) == ["Origem", "Destino"]
    assert decidir(f, O, "manter")
    assert r.pendencias(f) == ["Destino"]
    assert decidir(f, D, "usar")
    v.revalidar(f, dados)
    assert not r.pendencias(f) and (f[O], f[D]) == ("Vila/SP", "Gama/MG")
