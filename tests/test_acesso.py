"""A política da FAEG não cria contas no primeiro login."""
from pathlib import Path
import pytest

from faeg_app.acesso import Configuracao, avaliar, configurar, GOOGLE

CONFIG = Configuracao('app', {'101': 'ana@example.invalid'}, frozenset({'ana@example.invalid'}))
IDENTIDADE = dict(is_logged_in=True, provider='google', iss='https://accounts.google.com',
                  aud='app', sub='101', email_verified=True, email='ana@example.invalid', exp=200)


@pytest.mark.parametrize('mudancas,resultado', [
    ({},'liberado'), ({'email':'ANA@EXAMPLE.INVALID'},'liberado'),
    ({'sub':'202'},'sem_permissao'), ({'email':'outra@example.invalid'},'sem_permissao'),
    ({'sub':''},'negado'), ({'email_verified':False},'negado'),
    ({'email_verified':'false'},'negado'), ({'is_logged_in':False},'inicio'),
    ({'iss':'https://example.invalid'},'negado'), ({'provider':'outro'},'negado'),
    ({'aud':'outro'},'negado'), ({'exp':100},'expirado'), ({'exp':None},'expirado'),
])
def test_decisao(mudancas,resultado):
    assert avaliar({**IDENTIDADE, **mudancas}, CONFIG, 100) == resultado


def test_lista_vazia():
    assert avaliar(IDENTIDADE, Configuracao('app', {}), 100) == 'sem_permissao'


def test_entrada_protegida():
    app = (Path(__file__).resolve().parents[1]/'app.py').read_text(encoding='utf8')
    assert app.index('exigir_acesso(provedor)') < app.index('from faeg_app.bootstrap import')
    assert 'ContaLocal' not in app and 'demonstracao' not in app


def privado():
    return {
        "auth": {
            "google": {"client_id": "teste.apps.googleusercontent.com", "client_secret": "teste",
                       "server_metadata_url": GOOGLE},
            "redirect_uri": "https://teste.example.invalid/oauth2callback",
            "cookie_secret": "ficticio" * 6,
        },
        "acesso_faeg": {"autorizados": ["exemplo-ficticio-01@gmail.com", "ana@example.invalid"]},
    }


@pytest.mark.parametrize("mudancas,permitida", [
    ({"email": "exemplo-ficticio-01@gmail.com"}, True),
    ({"email": "EXEMPLO-FICTICIO-01@GMAIL.COM"}, True),
    ({"email": "exemplo-ficticio-01+outro@gmail.com"}, False),
    ({"email": "exemplo-ficticio-01@gmail.com", "email_verified": False}, False),
    ({"email": "ana@example.invalid", "hd": "example.invalid"}, True),
    ({"email": "ana@example.invalid"}, False),
    ({"email": "ana@example.invalid", "hd": "outro.invalid"}, False),
    ({"email": "outra@example.invalid", "hd": "example.invalid"}, False),
    ({"email": "ana@example.invalid", "hd": "example.invalid", "sub": ""}, False),
    ({"email": "ana@example.invalid", "hd": "example.invalid", "exp": 100}, False),
    ({"email": "ana@example.invalid", "hd": "example.invalid", "provider": "outro"}, False),
    ({"email": "ana@example.invalid", "hd": "example.invalid", "aud": "outra"}, False),
])
def test_entrada_nominal_google(mudancas, permitida):
    cfg = configurar(privado())
    dados = dict(IDENTIDADE, aud=cfg.cliente)
    assert (avaliar({**dados, **mudancas}, cfg, 100) == 'liberado') is permitida


def test_vinculo_prevalece_sobre_dominio_e_email():
    modelo = privado()
    modelo['acesso_faeg']['contas'] = {'101': 'ana@example.invalid'}
    cfg = configurar(modelo)
    dados = dict(IDENTIDADE, aud=cfg.cliente, hd='example.invalid')
    assert avaliar(dados, cfg, 100) == 'liberado'
    assert avaliar(dict(dados, sub='202'), cfg, 100) == 'sem_permissao'
    assert avaliar(dict(dados, email='exemplo-ficticio-01@gmail.com'), cfg, 100) == 'sem_permissao'


@pytest.mark.parametrize("lista", ["ana@example.invalid", ["*@example.invalid"], [None],
                                    ["ana@example.invalid", "ANA@EXAMPLE.INVALID"]])
def test_lista_malformada_nao_libera(lista):
    modelo = privado()
    modelo["acesso_faeg"]["autorizados"] = lista
    with pytest.raises(ValueError):
        configurar(modelo)


def test_sem_configuracao_de_acesso_nao_libera():
    modelo = privado()
    modelo["acesso_faeg"] = {}
    cfg = configurar(modelo)
    assert avaliar(dict(IDENTIDADE, aud=cfg.cliente, hd="example.invalid"), cfg, 100) == "sem_permissao"


def test_sem_https_externo_nao_libera():
    modelo = privado()
    modelo["auth"]["redirect_uri"] = "http://teste.example.invalid/oauth2callback"
    with pytest.raises(ValueError):
        configurar(modelo)


def test_identifica_retorno_da_instalacao_faeg(monkeypatch):
    from faeg_app import acesso
    from unittest.mock import MagicMock
    monkeypatch.setattr("importlib.util.find_spec", lambda nome: True)
    modelo = privado()
    monkeypatch.setattr(acesso.st, "secrets", modelo)
    monkeypatch.setattr(acesso.st, "user", MagicMock())
    google = acesso.Google()
    assert google.consultar()[0] and not google.virada_faeg
    modelo["auth"]["redirect_uri"] = "https://testefaeg.streamlit.app/oauth2callback"
    assert google.consultar()[0] and google.virada_faeg
    modelo["auth"]["redirect_uri"] = "https://faegsolucoes.streamlit.app/oauth2callback"
    assert google.consultar()[0] and google.virada_faeg
