"""Chaves de comparação. O valor informado continua íntegro no cadastro."""
import re
import unicodedata


def texto(valor):
    base = unicodedata.normalize("NFKD", str(valor or "").casefold())
    caracteres = "".join(c for c in base if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+", caracteres))


def identificador(valor):
    return texto(valor).replace(" ", "")


def documentos(viagem):
    def notas(valor):
        return tuple(sorted(filter(None, map(identificador, re.split(r"[,;\n]+", valor or "")))))
    return tuple(notas(getattr(viagem, k, None))
                 for k in ("cte_numero", "nfe_carga", "mdfe_numero", "ciot_numero"))


def mesma_evidencia(anterior, atual):
    """Dentro de uma despesa candidata, distinguir somente comprovantes identificados."""
    a, b = [identificador(item.get("referencia_comprovante")) for item in (anterior, atual)]
    if a and b:
        return a == b
    return texto(anterior.get("descricao_detalhe")) == texto(atual.get("descricao_detalhe"))
