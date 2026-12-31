"""Dias de Brasília e recuperação em uma nova sessão com dados fictícios."""
import ast
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest
from sqlalchemy import event, text
from sqlalchemy.exc import OperationalError

from database.models import RegistroGravacao, RecebimentoFrete
from faeg_app import core, gravacao as g, horario, registros, relatorios_ui
from faeg_app.recebimentos import registrar
from tests.test_gravacao import fabrica, dados, historico


@pytest.mark.parametrize("dia,hora,minuto", [
    (date(2026,12,31),20,59), (date(2026,12,31),21,0), (date(2026,12,31),23,59),
    (date(2027,1,1),0,0), (date(2027,1,1),0,5), (date(2027,1,1),22,30),
    (date(2027,1,31),23,59), (date(2028,2,29),21,30),
])
@pytest.mark.parametrize("servidor", [timezone.utc, horario.BRASILIA])
def test_dia_operacional_independe_do_servidor(monkeypatch, dia, hora, minuto, servidor):
    instante = datetime(dia.year, dia.month, dia.day, hora, minuto, tzinfo=horario.BRASILIA)

    class Relogio(datetime):
        @classmethod
        def now(cls, tz=None):
            return instante.astimezone(tz or servidor)

    monkeypatch.setattr(horario, "datetime", Relogio)
    s = {}
    monkeypatch.setattr(core, "st", Mock(session_state=s))
    core.carregar_estado_viagem(0, [])
    assert s["form_data"]["data_op"] == relatorios_ui.hoje_local() == dia
    assert horario.em_brasilia(instante.astimezone(timezone.utc).replace(tzinfo=None)) == instante
    s["form_data"]["data_op"] = date(2026, 11, 15)
    core.carregar_estado_viagem(0, [])
    assert s["form_data"]["data_op"] == date(2026, 11, 15)


def test_sem_datas_implicitas_do_servidor():
    raiz = Path(__file__).resolve().parents[1]
    for pasta in ("faeg_app", "database", "views"):
        for arquivo in (raiz / pasta).rglob("*.py"):
            for no in ast.walk(ast.parse(arquivo.read_text(encoding="utf-8-sig"))):
                if isinstance(no, ast.Call) and isinstance(no.func, ast.Attribute):
                    assert no.func.attr != "today", (arquivo, no.lineno)
                    if no.func.attr == "now" and ast.unparse(no.func.value).endswith("datetime"):
                        assert no.args or no.keywords, (arquivo, no.lineno)


def conta(nome="alfa"):
    return {"_conta_faeg": "operador-teste-" + nome}


def falha(*_):
    raise OSError("Falha de teste")


def pix(abrir, estado, evento=None):
    with g.escrita(abrir, estado) as db:
        registrar(db, 1, (), 500, dados("PIX-FICTICIO-456"))
        if evento:
            event.listen(db, evento, falha)
        g.confirmar(db, estado, operacao="receber", referencia=1, somente_na_aba=True)


def test_confirmacao_em_outra_sessao_e_outra_conta(fabrica, monkeypatch):
    motor = fabrica.kw["bind"]
    primeira = conta()
    with monkeypatch.context() as falhas:
        falhas.setattr(g, "resultado", lambda *_: None)
        with pytest.raises(g.Conflito, match="sem confirmação"):
            pix(fabrica, primeira, "after_commit")
    pedido = primeira[g.PENDENTE]
    with pytest.raises(g.Conflito):
        pix(fabrica, primeira)
    segunda = conta()
    for _ in range(2):
        [(item, resultado)] = registros.recentes(motor, segunda)
        assert resultado == "confirmada" and item.codigo == pedido["codigo"]
        assert item.referencia == 1 and item.operacao == "receber"
        assert "PIX-FICTICIO" not in str(item) and primeira["_conta_faeg"] not in str(item)
        assert "somente_na_aba" not in segunda and len(historico(fabrica)) == 1
    assert registros.recentes(motor, conta("beta")) == []
    assert registros.consultar(motor, registros.titular(conta("beta")), item.codigo) == "pendente"
    assert registros.consultar(motor, item.titular, "0"*32) == "pendente"
    outra = dict(conta("beta"), **{g.PENDENTE: pedido})
    g.verificar_pendencia(Mock(session_state=outra), motor)
    assert "somente_na_aba" not in outra and g.PENDENTE in outra
    g.verificar_pendencia(Mock(session_state=primeira), motor)
    assert primeira["somente_na_aba"] and g.PENDENTE not in primeira
    assert len(historico(fabrica)) == 1


def test_falha_antes_do_commit_nao_aparece_como_confirmada(fabrica):
    motor = fabrica.kw["bind"]
    with pytest.raises(g.Conflito):
        pix(fabrica, conta(), "before_commit")
    assert not historico(fabrica)
    lista = registros.recentes(motor, conta())
    if motor.dialect.name == "postgresql":
        assert [s for _, s in lista] == ["desfeita"]
    else:
        assert not lista
    pix(fabrica, conta())
    assert len(historico(fabrica)) == 1
    assert [s for _,s in registros.recentes(motor, conta())].count("confirmada") == 1


def test_operacao_em_andamento_e_rollback(fabrica):
    motor = fabrica.kw["bind"]
    if motor.dialect.name != "postgresql":
        # Uma transação SQLite não confirmada tampouco pode aparecer como sucesso.
        with g.escrita(fabrica, conta()) as db:
            registros.preparar(db, conta(), {"xid": None}, "receber", 1)
            assert registros.recentes(motor, conta()) == []
        assert registros.recentes(motor, conta()) == []
        return
    estado = conta()
    with g.escrita(fabrica, estado) as db:
        registrar(db, 1, (), 500, dados("INCOMPLETO"))
        pedido = {"xid": db.scalar(text("SELECT pg_current_xact_id()::text"))}
        registros.preparar(db, estado, pedido, "receber", 1)
        [(item, situacao)] = registros.recentes(motor, conta())
        assert situacao == "pendente" and item.codigo == pedido["codigo"]
        assert registros.consultar(motor, item.titular, item.codigo) == "pendente"
        assert not historico(fabrica)
    assert registros.consultar(motor, item.titular, item.codigo) == "desfeita"
    assert not historico(fabrica)


def test_sem_prova_mantem_bloqueio_e_nao_afeta_outra_conta(fabrica):
    motor = fabrica.kw["bind"]
    with fabrica.begin() as db:
        db.add(RegistroGravacao(codigo="a"*32, titular=registros.titular(conta()),
               destino=registros._destino(motor), operacao="receber", instante=datetime(2027,1,1),
               situacao="pendente"))
    with pytest.raises(g.Conflito, match="conferência"):
        pix(fabrica, conta())
    assert not historico(fabrica)
    pix(fabrica, conta("beta"))
    assert len(historico(fabrica)) == 1
    assert [s for _,s in registros.recentes(motor, conta())] == ["pendente"]


def test_sem_registro_duravel_nao_confirma_negocio(fabrica):
    motor = fabrica.kw["bind"]
    def falhar(conn, cursor, sql, *_):
        if "INSERT INTO" in sql and "registros_gravacao" in sql:
            raise OperationalError("offline", (), Exception())
    event.listen(motor, "before_cursor_execute", falhar)
    try:
        with pytest.raises(OperationalError):
            pix(fabrica, conta())
    finally:
        event.remove(motor, "before_cursor_execute", falhar)
    assert not historico(fabrica) and registros.recentes(motor, conta()) == []


def test_pix_conjunto_um_protocolo_por_operacao(fabrica):
    from faeg_app import recebimento_conjunto as rc
    from tests.test_controles_financeiros import outro
    from tests.test_recebimento_conjunto import lista
    outro(fabrica)
    estado = conta()
    itens = lista(fabrica)
    with g.escrita(fabrica, estado) as db:
        numero = rc.registrar_conjunto(db, 1, itens, {1:30000, 2:20000}, 50000,
                                      date(2027,1,4), "Pix", "REF-TESTE")
        g.confirmar(db, estado, operacao="conjunto", referencia=numero)
    [(item, situacao)] = registros.recentes(fabrica.kw["bind"], conta())
    assert situacao == "confirmada" and item.referencia == numero
    with fabrica() as db:
        assert db.query(RecebimentoFrete).count() == 2
        assert sum(r.valor_recebido for r in db.query(RecebimentoFrete)) == 500


def test_protocolo_anterior_aos_dez_ultimos_e_pendencia_antiga(fabrica):
    motor = fabrica.kw["bind"]
    with fabrica.begin() as db:
        for n in range(1, 14):
            db.add(RegistroGravacao(codigo=f"{n:010x}" + "c"*22, titular=registros.titular(conta()),
                   destino=registros._destino(motor), operacao="receber", instante=datetime(2027, 1, n),
                   situacao="pendente" if n == 1 else "confirmada"))
    recentes = registros.recentes(motor, conta())
    assert len(recentes) == 11 and recentes[0][1] == "pendente"
    item, resultado = registros.por_protocolo(motor, conta(), "0000000002")
    assert resultado == "confirmada" and item not in [r for r,_ in recentes]
    assert registros.por_protocolo(motor, conta(), " 000000000A ")[0].instante.day == 10
    with pytest.raises(ValueError, match="resultado único"):
        registros.por_protocolo(motor, conta("beta"), "0000000002")
    with pytest.raises(ValueError, match="dez caracteres"):
        registros.por_protocolo(motor, conta(), "%_________")
    with fabrica.begin() as db:
        db.add(RegistroGravacao(codigo="0000000002" + "d"*22, titular=registros.titular(conta()),
               destino=registros._destino(motor), operacao="receber", instante=datetime(2027,1,15),
               situacao="desfeita"))
    with pytest.raises(ValueError, match="resultado único"):
        registros.por_protocolo(motor, conta(), "0000000002")


def test_outro_destino_nao_herda_protocolo(fabrica):
    motor = fabrica.kw["bind"]
    with fabrica.begin() as db:
        db.add(RegistroGravacao(codigo="e"*32, titular=registros.titular(conta()), destino="f"*64,
               operacao="viagem", instante=datetime(2027,1,1), situacao="confirmada"))
    assert not registros.recentes(motor, conta())
    assert registros.consultar(motor, registros.titular(conta()), "e"*32) == "pendente"
    with pytest.raises(ValueError):
        registros.por_protocolo(motor, conta(), "e"*10)


def test_sessao_de_manutencao_nao_cria_reserva(fabrica):
    motor = fabrica.kw["bind"]
    with pytest.raises(g.Conflito, match="liberação manual"):
        pix(fabrica, dict(conta(), _periodo_faeg="manutencao"))
    assert not historico(fabrica) and not registros.recentes(motor, conta())
