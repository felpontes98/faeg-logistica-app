"""Entrada FAEG. Executar antes de importar o núcleo, os relatórios e o banco."""
import base64
from contextlib import contextmanager
import time
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from html import escape
from pathlib import Path
from urllib.parse import urlparse

import streamlit as st

from faeg_app.theme import controle_aparencia

GOOGLE = "https://accounts.google.com/.well-known/openid-configuration"
PASTA = Path(__file__).resolve().parents[1] / "assets"


@dataclass(frozen=True)
class Configuracao:
    cliente: str
    contas: dict[str, str]
    autorizados: frozenset[str] = frozenset()


def endereco(email):
    if not isinstance(email, str) or email != email.strip() or not email.isascii():
        return ""
    if email.count("@") != 1 or any(c.isspace() or c in "*?,;<>/" for c in email):
        return ""
    nome, dominio = email.lower().split("@")
    if not nome or not dominio or "." not in dominio or not all(dominio.split(".")):
        return ""
    return email.lower()


def configurar(secoes):
    """Usa apenas configuração do servidor. Uma lista vazia não libera ninguém."""
    auth = secoes["auth"]
    google = auth["google"]
    permissoes = secoes["acesso_faeg"]
    contas = permissoes.get("contas", {})
    lista = permissoes.get("autorizados", [])
    cliente = google["client_id"]
    retorno = urlparse(auth["redirect_uri"])
    if (google.get("server_metadata_url") != GOOGLE
            or retorno.path != "/oauth2callback" or not retorno.hostname
            or retorno.query or retorno.fragment or retorno.params or retorno.username or retorno.password
            or not (retorno.scheme == "https" or (retorno.scheme == "http"
                    and retorno.hostname in ("localhost", "127.0.0.1")))
            or not cliente.endswith(".apps.googleusercontent.com")
            or not google["client_secret"].strip() or len(auth["cookie_secret"]) < 32
            or not isinstance(contas, Mapping) or not isinstance(lista, (list, tuple))):
        raise ValueError("Configuração incompleta.")
    if any(not isinstance(k, str) or not k.strip() or k != k.strip() or not endereco(v)
           for k, v in contas.items()) or any(not endereco(v) for v in lista):
        raise ValueError("Contas incompletas.")
    pares = {k: endereco(v) for k, v in contas.items()}
    permitidos = frozenset(map(endereco, lista))
    if (len(set(pares.values())) != len(pares) or len(permitidos) != len(lista)
            or not set(pares.values()).issubset(permitidos)):
        raise ValueError("Revise a lista de acesso.")
    return Configuracao(cliente, pares, permitidos)


def avaliar(dados, cfg, agora):
    if dados.get("is_logged_in") is not True:
        return "inicio"
    sub = dados.get("sub")
    email = endereco(dados.get("email"))
    if (dados.get("provider") != "google"
            or dados.get("iss") not in ("accounts.google.com", "https://accounts.google.com")
            or dados.get("aud") != cfg.cliente
            or (dados.get("email_verified") is not True and dados.get("email_verified") != "true")
            or not isinstance(sub, str) or not sub.strip() or sub != sub.strip()
            or not email):
        return "negado"
    fim = dados.get("exp")
    if type(fim) is not int or fim <= agora:
        return "expirado"
    if email not in cfg.autorizados:
        return "sem_permissao"
    # Uma conta vinculada nunca pode entrar com outro sub ou por outro endereço.
    if sub in cfg.contas or email in cfg.contas.values():
        return "liberado" if cfg.contas.get(sub) == email else "sem_permissao"
    # Para e-mails nominais ainda sem vínculo, aceitar apenas endereços hospedados
    # pelo próprio Google. O domínio, sozinho, nunca autoriza acesso.
    dominio = email.split("@")[1]
    hd = dados.get("hd")
    if dominio == "gmail.com" or (isinstance(hd, str) and hd.lower() == dominio):
        return "liberado"
    return "sem_permissao"


class Google:
    # O retorno do Google distingue a instalação oficial das demais.
    virada_faeg = False

    def consultar(self):
        from streamlit.errors import StreamlitSecretNotFoundError
        from importlib.util import find_spec
        if not find_spec("authlib"):
            return None, {}
        try:
            cfg = configurar(st.secrets)
            self.virada_faeg = urlparse(st.secrets["auth"]["redirect_uri"]).hostname in (
                "testefaeg.streamlit.app", "faegsolucoes.streamlit.app")
            return cfg, st.user.to_dict()
        except (StreamlitSecretNotFoundError, KeyError, AttributeError, ValueError, TypeError):
            return None, {}

    def entrar(self):
        st.login("google")

    def sair(self):
        st.logout()


@lru_cache(maxsize=1)
def estilos():
    texto = (PASTA / "acesso.css").read_text(encoding="utf-8")
    for marca, arquivo in (("MONTSERRAT", "montserrat-latin.woff2"),
                           ("FONTE_G", "google-sans.woff2"), ("ICONE_G", "google.png"),
                           ("CENA", "estrada.svg"),):
        texto = texto.replace("__" + marca + "__", base64.b64encode((PASTA / arquivo).read_bytes()).decode())
    return "<style>" + texto + "</style>"


def sair(provedor):
    st.session_state.clear()
    provedor.sair()


@st.dialog("Sair da conta?")
def confirmar_saida(provedor):
    st.write("Você perderá as alterações que ainda não salvou nesta aba.")
    if st.button("Continuar no sistema", key="acesso_cancelar", width="stretch"):
        st.rerun()
    if st.button("Confirmar saída", key="acesso_confirmar", width="stretch", type="primary"):
        sair(provedor)
        st.stop()


def lateral(provedor, conta, vencimento):
    segundos = vencimento - time.time()
    if 0 < segundos <= 600:
        st.warning("Sua sessão vence em até 10 minutos. Salve a viagem ou o rascunho antes de entrar novamente.")
    with st.sidebar:
        st.html('<div style="border-top:1px solid #395266;padding:15px 0 2px;text-align:center;'
                'font:500 11px/1.5 var(--faeg-font);color:#bbd0dd">Conta conectada'
                f'<div style="font-size:12px;color:#fff;overflow-wrap:anywhere">{escape(conta)}</div></div>')
        with st.expander("Identificador da minha conta"):
            st.write("Use somente para a conferência privada com o responsável da FAEG.")
            st.code(st.session_state["_conta_faeg"], language=None)
        pediu_saida = st.button("Sair da conta", key="acesso_sair", icon=":material/logout:", width="stretch")
    if pediu_saida:
        confirmar_saida(provedor)


@contextmanager
def painel_entrada(titulo, texto, *, ambientes=False):
    st.html(estilos())
    with st.container(key="acesso_faeg"):
        st.html('<div class="marca-faeg" role="img" aria-label="FAEG Soluções Empresariais e Logísticas"></div>'
                '<div class="titulo-faeg">Gestão logística</div>')
        with st.container(key="entrada_faeg"):
            categoria = "Ambientes" if ambientes else "Acesso à plataforma"
            simbolo = "ambientes" if ambientes else "acesso"
            st.html(f'<div class="texto-faeg"><div class="categoria-faeg categoria-{simbolo}">'
                    f'{categoria}</div>'
                    f'<h1>{escape(titulo)}</h1><p>{escape(texto)}</p></div>')
            yield
    controle_aparencia()


def mostrar(provedor, situacao, dados):
    identificador = dados["sub"] if situacao == "sem_permissao" else None
    if situacao == "sem_permissao":
        situacao = "negado"
    titulo, texto = {
        "inicio": ("Entrar no sistema", "Use sua conta Google autorizada pela FAEG."),
        "negado": ("Conta sem acesso", "Essa conta não tem acesso à FAEG. Selecione outra conta ou procure o responsável pelo sistema."),
        "expirado": ("Sessão encerrada", "Para continuar, entre novamente com sua conta Google."),
        "indisponivel": ("Acesso indisponível", "A entrada com Google ainda não está configurada. Procure o responsável pelo sistema."),
    }[situacao]
    with painel_entrada(titulo, texto):
        if situacao == "inicio":
            if st.button("Entrar com o Google", key="acesso_google", width="stretch"):
                provedor.entrar()
        elif situacao in ("expirado", "negado"):
            if st.button("Voltar ao login", key="acesso_voltar", width="stretch", icon=":material/arrow_back:"):
                sair(provedor)
                st.stop()
        with st.expander("Precisa de ajuda?"):
            st.write("Use a conta Google que recebeu autorização. Se houver mais de uma conta no aparelho, confira qual escolheu. A FAEG não solicita sua senha do Google.")
            if identificador:
                st.write("Identificador desta conta Google para conferência privada com o responsável pelo sistema.")
                st.code(identificador, language=None)
        st.html('<div class="restrito-faeg">Acesso restrito à equipe FAEG</div>')


def exigir_acesso(provedor):
    cfg, dados = provedor.consultar()
    situacao = avaliar(dados, cfg, time.time()) if cfg is not None else "indisponivel"
    anterior = st.session_state.get("_conta_faeg")
    if anterior is not None and (situacao != "liberado" or anterior != dados.get("sub")):
        st.session_state.clear()
    if situacao != "liberado":
        mostrar(provedor, situacao, dados)
        st.stop()
    st.session_state["_conta_faeg"] = dados["sub"]
    return dados["email"], dados["exp"]
