"""Processo descartável para a prova de reinício. Recebe a URL local em memória."""
import os
from pathlib import Path
from types import SimpleNamespace


def executar(url, preparo, conta, fase="interface", numero=None):
    assert __debug__ and url.host == "127.0.0.1" and url.database == "faeg_oficial"
    assert url.username == "faeg_app_oficial"
    pasta = Path(url.query["sslrootcert"]).parent
    assert pasta.name == "dados" and pasta.parent.name.startswith("faeg-teste-pg-")
    os.environ.update(DATABASE_URL=url.render_as_string(hide_password=False),
                      PYTHON_DOTENV_DISABLED="1", STREAMLIT_BROWSER_GATHER_USAGE_STATS="false")
    from database import connection
    assert connection.engine.url == url
    from faeg_app import acesso, virada
    if fase == "interface":
        import time
        from streamlit.testing.v1 import AppTest
        from faeg_app.versao import identificacao
        from faeg_app import cep

        def consultar(self):
            self.virada_faeg = True
            email = "operador@example.invalid"
            return (acesso.Configuracao("teste", {conta: email}, frozenset({email})),
                    dict(is_logged_in=True, provider="google", iss="accounts.google.com",
                         aud="teste", sub=conta, email=email, email_verified=True, exp=int(time.time())+600))
        acesso.Google.consultar = consultar
        cep.consultar_viacep = lambda *_args, **_kwargs: None
        app = AppTest.from_file(str(Path(__file__).parents[2]/"app.py"), default_timeout=20)
        app.secrets["migracao_manual"] = dict(preparo, liberada=False)
        app.run()
        assert not app.exception and any("Acesso pausado" in w.value for w in app.warning)
        assert not app.radio
        app.secrets["migracao_manual"] = preparo
        app.run()
        assert not app.exception and not app.error
        assert app.session_state["_periodo_faeg"] == "producao"
        assert any(identificacao() in c.value for c in app.caption)
        for n in range(11):
            menu = app.radio(key="menu_operacional_radio")
            assert len(menu.options) == 11
            menu.set_value(menu.options[n])
            app.run()
            assert not app.exception and not app.error, n+1
            assert app.radio(key="menu_operacional_radio").value.startswith(f"{n+1}.")
        return

    from sqlalchemy import event
    from faeg_app import gravacao as g
    from faeg_app.recebimentos import registrar
    from tests.test_gravacao import dados
    assert fase in ("before_commit", "after_commit")
    estado = {"_conta_faeg": conta}
    virada.st = SimpleNamespace(session_state=estado, secrets={"migracao_manual": preparo})
    virada.exigir_liberacao(SimpleNamespace(virada_faeg=True))
    with g.escrita(connection.SessionLocal, estado) as db:
        registrar(db, numero, (), 500, dados(f"PIX-FICTICIO-{numero}"))
        event.listen(db, fase, lambda *_: os._exit(35), once=True)
        g.confirmar(db, estado, operacao="receber", referencia=numero)
    raise AssertionError("Ponto de interrupção não alcançado")
