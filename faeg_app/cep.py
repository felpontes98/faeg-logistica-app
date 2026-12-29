"""P05. Regras de endereço independentes do provedor, da tela e da persistência."""
from dataclasses import dataclass
from http.client import HTTPSConnection, HTTPException
import json
import re
from time import monotonic

CAMPOS = ("endereco_completo", "cidade", "uf")
UFS = frozenset("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())
LIMITE = 3
INVALIDO = "Informe oito dígitos de CEP, com ou sem hífen, ou deixe o campo vazio."
INCONSISTENTE = "Resposta de CEP inválida. Confira o endereço manualmente."
AUSENTE = "CEP não encontrado. Confira o código ou preencha o endereço manualmente."
DEMORA = "A consulta ultrapassou 3 segundos. Você pode preencher o endereço manualmente."
INDISPONIVEL = "Consulta indisponível. Você pode preencher o endereço manualmente."


def digitos(valor):
    if isinstance(valor, str) and re.fullmatch(r"[0-9]{5}-?[0-9]{3}", valor.strip()):
        return valor.strip().replace("-", "")
    return ""


def formatar(valor):
    cep = digitos(valor)
    return f"{cep[:5]}-{cep[5:]}" if cep else valor.strip()


def consultar_viacep(cep, *, timeout=LIMITE):
    """Somente o CEP vai na URL. Não seguir redirecionamento para outro host."""
    if not digitos(cep) or len(cep) != 8:
        raise ValueError(INVALIDO)
    conexao = HTTPSConnection("viacep.com.br", timeout=timeout)
    try:
        conexao.request("GET", f"/ws/{cep}/json/", headers={"Accept": "application/json"})
        resposta = conexao.getresponse()
        if resposta.status != 200:
            raise OSError(INDISPONIVEL)
        dados = resposta.read(16385)
        if len(dados) > 16384:
            raise ValueError(INCONSISTENTE)
        return json.loads(dados)
    except (HTTPException, RecursionError) as erro:
        raise OSError(INDISPONIVEL) from erro
    finally:
        conexao.close()


def validar(cep, dados):
    if not isinstance(dados, dict):
        raise ValueError(INCONSISTENTE)
    if dados.get("erro") in (True, "true"):
        raise ValueError(AUSENTE)
    if dados.get("erro") not in (None, False, "false") or not cep or digitos(dados.get("cep")) != cep:
        raise ValueError(INCONSISTENTE)

    def ler(nome):
        texto = dados.get(nome, "")
        if not isinstance(texto, str) or any(not c.isprintable() for c in texto):
            raise ValueError(INCONSISTENTE)
        return texto.strip()

    endereco = " - ".join(filter(None, (ler("logradouro"), ler("bairro"))))
    cidade, uf = ler("localidade"), ler("uf").upper()
    if (not (endereco or cidade or uf) or len(endereco) > 250 or len(cidade) > 100
            or (uf and uf not in UFS)):
        raise ValueError(INCONSISTENTE)
    # Nunca incorporar número, complemento, identificadores ou metadados da consulta.
    return {k: v for k, v in zip(CAMPOS, (endereco, cidade, uf)) if v}


@dataclass(frozen=True, eq=False)
class Pedido:
    """Identidade única mesmo ao voltar ao mesmo CEP ou abrir outra ficha."""
    cep: str


class Endereco:
    def __init__(self, ficha=None):
        ficha = ficha or {}
        self.cep = formatar(ficha.get("cep") or "")
        self.valores = {k: ficha.get(k) or "" for k in CAMPOS}
        self.manuais = {k for k, v in self.valores.items() if v}
        self.sugestoes = {}
        self.aviso = INVALIDO if self.cep and not digitos(self.cep) else ""
        self.pendente = None
        self.consultado = False

    def editar(self, campo, valor):
        # Uma remoção deliberada também é uma decisão manual.
        self.manuais.add(campo)
        self.valores[campo] = valor
        self.sugestoes.pop(campo, None)

    def iniciar(self, entrada, repetir=False):
        cep = formatar(entrada)
        if cep == self.cep and not repetir:
            return None
        self.cep = cep
        self.sugestoes.clear()
        self.pendente = None
        self.consultado = False
        self.aviso = ""
        for campo in self.valores.keys() - self.manuais:
            self.valores[campo] = ""
        if not digitos(cep):
            self.aviso = INVALIDO if cep else ""
            return None
        self.pendente = Pedido(digitos(cep))
        return self.pendente

    def concluir(self, pedido, dados, cache, erro=""):
        if pedido is None or pedido is not self.pendente:
            return False
        self.pendente = None
        self.consultado = True
        if erro:
            self.aviso = erro
            return False
        try:
            retorno = validar(pedido.cep, dados)
        except ValueError as exc:
            self.aviso = str(exc)
            return False
        if len(cache) >= 64 and pedido.cep not in cache:
            cache.pop(next(iter(cache)))
        cache[pedido.cep] = retorno
        self._preencher(retorno)
        return True

    def _preencher(self, retorno):
        for campo, texto in retorno.items():
            if campo not in self.manuais:
                self.valores[campo] = texto
            elif self.valores[campo] != texto:
                self.sugestoes[campo] = texto

    def consultar(self, entrada, provedor, cache, repetir=False):
        pedido = self.iniciar(entrada, repetir)
        if pedido is None:
            return
        if pedido.cep in cache:
            self.pendente = None
            self.consultado = True
            self._preencher(cache[pedido.cep])
            return
        if provedor is None:
            self.concluir(pedido, None, cache, INDISPONIVEL)
            return
        inicio = monotonic()
        try:
            dados = provedor(pedido.cep, timeout=LIMITE)
            if monotonic() - inicio > LIMITE:
                raise TimeoutError
        except TimeoutError:
            self.concluir(pedido, None, cache, DEMORA)
        except (OSError, ValueError):
            self.concluir(pedido, None, cache, INDISPONIVEL)
        else:
            self.concluir(pedido, dados, cache)
