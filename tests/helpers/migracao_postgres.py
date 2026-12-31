"""Integração em cluster efêmero, TLS real e sessões independentes. Nenhuma URL externa."""
from pathlib import Path
import secrets
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import sessionmaker

import database.connection as conexoes
from database.models import (Base, Cliente, Veiculo, Motorista, Local, CicloOperacional, Viagem,
                             FreteFinanceiro, RecebimentoFrete)
from faeg_app import bootstrap, gravacao as g, registros, virada as v
from faeg_app.recebimentos import registrar
from tests.test_gravacao import dados
from tests.test_datas_gravacoes import falha

V024 = Path(__file__).parents[2] / "docs" / "V024_registros_gravacao.sql"


def estrutura_v023(admin):
    tabelas = [t for t in Base.metadata.sorted_tables if t.name != "registros_gravacao"]
    Base.metadata.create_all(admin, tables=tabelas)


def _contar(admin):
    with admin.connect() as cx:
        return {t: cx.exec_driver_sql(f'SELECT count(*) FROM public."{t}"').scalar_one()
                for t in inspect(cx).get_table_names(schema="public")}


def _validar(engine):
    with engine.connect() as cx:
        return bootstrap.conferir_estrutura(inspect(cx), Base.metadata.tables)


@pytest.fixture(scope="module")
def ambiente(request):
    cluster = request.config.faeg_teste_pg
    assert cluster.url.host == "127.0.0.1" and cluster.url.database == "postgres"
    assert cluster.url.username == "ensaio"
    senha = secrets.token_hex(24)
    with cluster.connect().execution_options(isolation_level="AUTOCOMMIT") as cx:
        pasta = Path(cx.exec_driver_sql("SHOW data_directory").scalar_one())
        assert pasta.name == "dados" and pasta.parent.name.startswith("faeg-teste-pg-")
        assert cx.exec_driver_sql("SHOW ssl").scalar_one() == "on"
        cx.exec_driver_sql("CREATE DATABASE faeg_oficial TEMPLATE template0")
        cx.exec_driver_sql("REVOKE ALL ON DATABASE faeg_oficial FROM PUBLIC")
        cx.exec_driver_sql(f"CREATE ROLE faeg_app_oficial LOGIN PASSWORD '{senha}'")
        cx.exec_driver_sql("GRANT CONNECT ON DATABASE faeg_oficial TO faeg_app_oficial")
    base = cluster.url.set(database="faeg_oficial", query={
        "sslmode": "verify-full", "channel_binding": "require", "sslrootcert": str(pasta/"server.crt")})
    admin = create_engine(base)
    url = base.set(username="faeg_app_oficial", password=senha)
    motor, segundo = create_engine(url), create_engine(url)
    try:
        estrutura_v023(admin)
        with sessionmaker(admin).begin() as db:
            db.add_all([Motorista(nome_completo="Fictício", cpf="EXEMPLO", cnh_numero="TESTE"),
                        Veiculo(descricao_marca="Van teste", placa="FIC0001")])
            db.add_all([Cliente(razao_social=f"Cliente fictício {i}", cnpj_cpf=f"FIC{i}")
                        for i in range(6)])
        antes = _contar(admin)
        assert len(antes) == 22 and sum(antes.values()) == 8
        assert [antes[t] for t in ("motoristas", "veiculos", "clientes", "locais")] == [1, 1, 6, 0]
        with admin.begin() as cx:
            for comando in (
                "REVOKE ALL ON SCHEMA public FROM PUBLIC",
                "GRANT USAGE ON SCHEMA public TO faeg_app_oficial",
                "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO faeg_app_oficial",
                "REVOKE UPDATE ON recebimentos_conjuntos FROM faeg_app_oficial",
                "GRANT DELETE ON clientes, copias_preenchimento, fornecedores, locais, motoristas, "
                "rascunhos_viagens, veiculos TO faeg_app_oficial",
                "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO faeg_app_oficial",
            ):
                cx.exec_driver_sql(comando)
        assert not _validar(motor)
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as cx:
            for _ in range(2):
                cx.exec_driver_sql(V024.read_text(encoding="utf8"))
        assert not _validar(motor) and not _validar(admin)
        with admin.begin() as cx:
            cx.exec_driver_sql("GRANT SELECT, INSERT, UPDATE ON registros_gravacao TO faeg_app_oficial")
        assert _validar(motor) and _validar(segundo)
        assert _contar(admin) == dict(antes, registros_gravacao=0)
        assert len(inspect(admin).get_sequence_names(schema="public")) == 18
        with motor.connect() as a, segundo.connect() as b:
            assert v._identidade(a) and v._identidade(b)
            assert a.exec_driver_sql("SELECT pg_backend_pid()").scalar_one() != b.exec_driver_sql(
                "SELECT pg_backend_pid()").scalar_one()
        preparo = dict(servidor=url.host, porta=url.port, banco=url.database, usuario=url.username,
                       backup_sha256="b"*64, liberada=True)
        _processo(url, preparo, "operador")
        assert _contar(admin) == dict(antes, registros_gravacao=0)
        with sessionmaker(motor).begin() as db:
            db.add_all([Local(nome_local="Origem", cidade="Alfa", uf="SP"),
                        Local(nome_local="Entrega", cidade="Beta", uf="MG")])
        yield admin, motor, segundo
    finally:
        for engine in (motor, segundo, admin):
            engine.dispose()


@pytest.fixture
def caso(ambiente, monkeypatch, request):
    admin, motor, segundo = ambiente
    prov = SimpleNamespace(virada_faeg=True)
    preparo = dict(servidor=motor.url.host, porta=motor.url.port, banco="faeg_oficial",
                   usuario="faeg_app_oficial", backup_sha256="b"*64, liberada=True)
    tela = SimpleNamespace(secrets={"migracao_manual": preparo}, session_state={})
    monkeypatch.setattr(v, "st", tela)

    def abrir(engine, conta=request.node.name):
        fabrica = sessionmaker(engine, autoflush=False)
        monkeypatch.setattr(conexoes, "engine", engine)
        monkeypatch.setattr(conexoes, "SessionLocal", fabrica)
        tela.session_state = {"_conta_faeg": conta}
        v.exigir_liberacao(prov)
        assert tela.session_state["_periodo_faeg"] == "producao"
        return fabrica, tela.session_state

    fabrica, s = abrir(motor)
    with fabrica.begin() as db:
        ciclo = CicloOperacional(id_cliente=1, nome_operacao="Individual fictício")
        db.add(ciclo)
        db.flush()
        viagem = Viagem(id_ciclo=ciclo.id_ciclo, id_motorista=1, id_veiculo=1,
                        id_local_coleta=1, id_local_entrega=2, codigo_viagem=f"V{ciclo.id_ciclo}",
                        id_frete_externo=f"FV{ciclo.id_ciclo:09d}", rota_origem="Alfa/SP", rota_destino="Beta/MG")
        db.add(viagem)
        db.flush()
        numero = viagem.id_viagem
        db.add(FreteFinanceiro(id_viagem=numero, id_cliente=1, valor_negociado_total=500))

    def pix(fab=fabrica, estado=s, evento=None):
        with g.escrita(fab, estado) as db:
            registrar(db, numero, (), 500, dados(f"PIX-FICTICIO-{numero}"))
            if evento:
                event.listen(db, evento, falha)
            g.confirmar(db, estado, operacao="receber", referencia=numero, atualizou=True)

    def baixas():
        with segundo.connect() as cx:
            return cx.scalars(select(RecebimentoFrete.valor_recebido).where(
                RecebimentoFrete.id_viagem == numero)).all()
    return SimpleNamespace(admin=admin, motor=motor, segundo=segundo, abrir=abrir, preparo=preparo,
                           tela=tela, s=s, fabrica=fabrica, pix=pix, baixas=baixas, numero=numero)


@pytest.mark.parametrize("evento,esperado", [("before_commit", "desfeita"), ("after_commit", "confirmada")])
def test_recuperacao_em_outra_sessao(caso, monkeypatch, evento, esperado):
    c = caso
    with monkeypatch.context() as falhas:
        falhas.setattr(g, "resultado", lambda *_: None)
        with pytest.raises(g.Conflito, match="sem confirmação"):
            c.pix(evento=evento)
    pedido = c.s[g.PENDENTE]
    with pytest.raises(g.Conflito, match="sem confirmação"):
        c.pix()
    c.motor.dispose()
    abrir2, segunda = c.abrir(c.segundo)
    [(item, situacao)] = registros.recentes(c.segundo, segunda)
    assert situacao == esperado and item.codigo == pedido["codigo"]
    assert registros.por_protocolo(c.segundo, segunda, item.codigo[:10])[1] == esperado
    assert registros.recentes(c.segundo, {"_conta_faeg": "outra"}) == []
    assert c.baixas() == ([120] if esperado == "confirmada" else [])
    g.verificar_pendencia(Mock(session_state=c.s), c.motor)
    assert g.PENDENTE not in c.s
    if esperado == "confirmada":
        assert c.s["atualizou"]
        with pytest.raises(g.Conflito, match="registrado"):
            c.pix(abrir2, segunda)
    else:
        assert "atualizou" not in c.s
        c.pix(abrir2, segunda)
    assert c.baixas() == [120]


def test_pausa_antes_da_reserva(caso):
    c = caso
    c.preparo["liberada"] = False
    with pytest.raises(g.Conflito, match="bloqueada"):
        c.pix()
    assert not c.baixas() and not registros.recentes(c.segundo, c.s)
    c.preparo["liberada"] = True
    c.pix()
    assert c.baixas() == [120]


def test_pausa_entre_reserva_e_confirmacao(caso, monkeypatch):
    c = caso
    preparar = registros.preparar

    def pausar(*args):
        preparar(*args)
        c.preparo["liberada"] = False

    with monkeypatch.context() as alteracao:
        alteracao.setattr(registros, "preparar", pausar)
        with pytest.raises(g.Conflito, match="bloqueada"):
            c.pix()
    assert c.baixas() == []
    c.preparo["liberada"] = True
    nova, s = c.abrir(c.segundo)
    assert [sit for _, sit in registros.recentes(c.segundo, s)] == ["desfeita"]
    c.pix(nova, s)
    assert c.baixas() == [120]


def test_revogacao_sem_reinicio_bloqueia_ate_revalidar(caso):
    c = caso
    with c.admin.begin() as cx:
        cx.exec_driver_sql("REVOKE UPDATE ON public.registros_gravacao FROM faeg_app_oficial")
    try:
        assert not _validar(c.motor)
        with pytest.raises(g.Conflito, match="bloqueada"):
            c.pix()
        assert not c.baixas()
    finally:
        with c.admin.begin() as cx:
            cx.exec_driver_sql("GRANT UPDATE ON public.registros_gravacao TO faeg_app_oficial")
    assert _validar(c.motor)
    c.pix()
    assert c.baixas() == [120]


def _processo(url, preparo, conta, fase="interface", numero=None):
    from multiprocessing import get_context
    from tests.helpers.sessao_manual import executar
    p = get_context("spawn").Process(target=executar, args=(url, preparo, conta, fase, numero))
    p.start()
    p.join(timeout=65)
    if p.is_alive():
        p.terminate()
        p.join(timeout=8)
        pytest.fail("Processo de teste excedeu o prazo")
    assert p.exitcode == (0 if fase == "interface" else 35)


@pytest.mark.parametrize("fase,situacao", [("before_commit", "desfeita"), ("after_commit", "confirmada")])
def test_queda_real_e_protocolo_apos_reinicio(caso, fase, situacao):
    c = caso
    _processo(c.motor.url, c.preparo, c.s["_conta_faeg"], fase, c.numero)
    c.segundo.dispose()
    abrir2, estado = c.abrir(c.segundo)
    [(item, resultado)] = registros.recentes(c.segundo, estado)
    assert resultado == situacao and item.referencia == c.numero
    for _ in range(2):
        assert registros.por_protocolo(c.segundo, estado, item.codigo[:10])[1] == situacao
    if situacao == "desfeita":
        assert c.baixas() == []
        c.pix(abrir2, estado)
    else:
        with pytest.raises(g.Conflito, match="registrado"):
            c.pix(abrir2, estado)
    assert c.baixas() == [120]


def test_copia_de_preenchimento_na_mesma_conta(caso, monkeypatch):
    from faeg_app import core, rascunhos_ui, recuperacao
    c = caso
    for modulo in (core, rascunhos_ui):
        monkeypatch.setattr(modulo, "SessionLocal", c.fabrica)
        monkeypatch.setattr(modulo, "st", c.tela)
    c.s["viagem_ativa_id"] = 0
    g.limpar_consultas()
    core.carregar_estado_viagem(0, [])
    c.s["form_data"]["tipo_material"] = "Material fictício"
    recuperacao.guardar(c.fabrica, c.s, 2)
    ref = c.s["_copia"]
    segunda, estado = c.abrir(c.segundo)
    assert not recuperacao.listar(segunda, {"_conta_faeg": "outro"})
    assert len(recuperacao.listar(segunda, estado)) == 1
    ficha = recuperacao.retomar(segunda, estado, ref["codigo"], ref["revisao"])
    assert ficha["form_data"]["tipo_material"] == "Material fictício"
    assert not c.baixas()
    g.limpar_consultas()


def test_pix_simultaneo_em_duas_sessoes_liberadas(caso):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    c = caso
    segunda, s2 = c.abrir(c.segundo)
    assert s2 is not c.s and s2 == c.s
    barreira = Barrier(2)

    def enviar(par):
        barreira.wait(timeout=8)
        try:
            c.pix(*par)
            return "salvo"
        except g.Conflito as erro:
            assert "registrado" in str(erro)
            return "repetido"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(enviar, [(c.fabrica, c.s), (segunda, s2)])) == ["repetido", "salvo"]
    assert c.baixas() == [120]
    assert [sit for _, sit in registros.recentes(c.segundo, s2)] == ["confirmada"]


def test_protocolo_em_aberto_nao_autoriza_reenvio(caso):
    c = caso
    outra, s2 = c.abrir(c.segundo)
    with g.escrita(c.fabrica, c.s) as db:
        pedido = {"xid": db.scalar(text("SELECT pg_current_xact_id()::text"))}
        registros.preparar(db, c.s, pedido, "receber", c.numero)
        [(item, situacao)] = registros.recentes(c.segundo, s2)
        assert situacao == "pendente" and item.codigo == pedido["codigo"]
        assert not c.baixas()
        # Ao fechar a sessão sem confirmação, a transação é desfeita.
    assert registros.por_protocolo(c.segundo, s2, item.codigo[:10])[1] == "desfeita"
    c.pix(outra, s2)
    assert c.baixas() == [120]


def test_duas_bases_mesma_conta_cache_e_gravacao(ambiente, request, monkeypatch):
    """Roda em cluster descartável. Duas threads no mesmo processo Streamlit."""
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier, local
    from faeg_app import ambientes, core

    admin, motor, segundo = ambiente
    cluster = request.config.faeg_teste_pg
    assert cluster.url.host == "127.0.0.1" and cluster.url.database == "postgres"
    senha = secrets.token_hex(24)
    with cluster.connect().execution_options(isolation_level="AUTOCOMMIT") as cx:
        cx.exec_driver_sql("CREATE DATABASE faeg_homologacao TEMPLATE template0")
        cx.exec_driver_sql("REVOKE ALL ON DATABASE faeg_homologacao FROM PUBLIC")
        cx.exec_driver_sql(f"CREATE ROLE faeg_app_homologacao LOGIN PASSWORD '{senha}'")
        cx.exec_driver_sql("GRANT CONNECT ON DATABASE faeg_homologacao TO faeg_app_homologacao")
    dono = create_engine(admin.url.set(database="faeg_homologacao"))
    url = dono.url.set(username="faeg_app_homologacao", password=senha)
    Base.metadata.create_all(dono)
    with dono.begin() as cx:
        for cmd in ["REVOKE ALL ON SCHEMA public FROM PUBLIC",
                    "GRANT USAGE ON SCHEMA public TO faeg_app_homologacao",
                    "GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA public TO faeg_app_homologacao",
                    "GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO faeg_app_homologacao"]:
            cx.exec_driver_sql(cmd)
        cx.execute(Cliente.__table__.insert(), dict(razao_social="Somente ensaio", cnpj_cpf="FICT-BASE"))

    def cfg(u, h):
        return dict(servidor=u.host, porta=u.port, banco=u.database, usuario=u.username,
                    liberada=True, backup_sha256=h*64)
    tela = local()
    config = dict(migracao_manual=cfg(motor.url, "a"), ambiente_teste=dict(cfg(url, "b"),
                  url=url.render_as_string(hide_password=False)))
    monkeypatch.setattr(ambientes, "st", tela)
    monkeypatch.setattr(v, "st", tela)
    monkeypatch.setattr(conexoes, "engine", motor)
    monkeypatch.setattr(conexoes, "SessionLocal", sessionmaker(motor, autoflush=False))
    barreira = Barrier(2, timeout=10)

    def conferir_aba(fase):
        tela.secrets = config
        tela.session_state = {"_conta_faeg": "ficticia"}
        v.exigir_liberacao(SimpleNamespace(virada_faeg=True, ambiente=fase))
        assert tela.session_state["_periodo_faeg"] == fase
        assert ambientes.motor_atual().url.database == ("faeg_oficial" if fase == "producao" else "faeg_homologacao")
        barreira.wait()
        for _ in range(20):
            itens = core.carregar_listas_base()[2]
            assert ("Somente ensaio" in [c["razao_social"] for c in itens]) == (fase == "homologacao")
        with ambientes.sessao() as s:
            s.add(Cliente(razao_social=fase, cnpj_cpf="FICT-DOIS"))
            s.commit()
        barreira.wait()
        with ambientes.sessao() as s:
            assert s.scalar(select(Cliente.razao_social).where(Cliente.cnpj_cpf == "FICT-DOIS")) == fase
        return True

    core.carregar_listas_base.clear()
    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            assert all(executor.map(conferir_aba, ["producao", "homologacao"]))
    finally:
        core.carregar_listas_base.clear()
        ambientes._segundo_banco(url)[0].dispose()
        ambientes._segundo_banco.cache_clear()
        dono.dispose()
