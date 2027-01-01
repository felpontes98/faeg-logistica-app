"""Consulta explícita ao Geoapify. Não persiste endereços, chaves ou resultados."""
from dataclasses import dataclass
from io import BytesIO
import heapq
import json
import math
import re
import threading
import time
from urllib import error, parse, request

from PIL import Image

PERFIS = {"drive": "Automóvel", "light_truck": "Caminhão leve · 3,5 t",
          "medium_truck": "Caminhão médio · 7,5 t", "truck": "Caminhão · 22 t",
          "heavy_truck": "Caminhão pesado · 40 t"}
CRITERIOS = {"balanced": "Equilibrada", "short": "Menor distância", "less_maneuvers": "Menos manobras"}
LIMITE = 16
_trava = threading.Lock()
_proxima = 0.


class Indisponivel(Exception):
    """Somente texto público, sem propagar URL, chave ou resposta do provedor."""


@dataclass(frozen=True)
class Ponto:
    texto: str
    lat: float
    lon: float
    tipo: str
    cidade: str = ""
    uf: str = ""
    numero: str = ""


@dataclass(frozen=True)
class Caminho:
    criterio: str
    km: float
    minutos: int
    trechos: tuple
    linhas: tuple


def endereco(local, resumo=""):
    if not local:
        return str(resumo or "").strip()
    campos = [local.get(k) for k in ("endereco_completo", "cidade", "uf", "cep")]
    partes = []
    for campo in campos:
        texto = " ".join(str(campo or "").split())
        if texto and texto.casefold() not in ", ".join(partes).casefold().split(", "):
            partes.append(texto)
    return ", ".join(partes) or str(resumo or "").strip()


def revisar(textos):
    if not 2 <= len(textos) <= LIMITE:
        raise ValueError(f"Selecione de 2 a {LIMITE} pontos por consulta.")
    for i, t in enumerate(textos, 1):
        revisar_endereco(t, i)


def revisar_endereco(t, i):
    if not isinstance(t, str) or not 4 <= len(t.strip()) <= 240:
        raise ValueError(f"Complete ou reduza o endereço do ponto {i}.")
    if re.search(r"@|https?://|[\r\n]|(?:\d[ .()/+-]*){10}|\b(?:cpf|cnpj|telefone|celular|contato|whatsapp|pix|falar com)\b", t, re.I):
        raise ValueError(f"Deixe apenas o endereço no ponto {i}. Remova contatos e documentos.")


def ordenar(fretes, ordem):
    """As chaves são internas. Nenhum identificador segue para o provedor."""
    if len(ordem) != len(fretes) or set(ordem) != set(fretes):
        raise ValueError("Inclua cada parada exatamente uma vez.")
    pos = {x: i for i, x in enumerate(ordem)}
    for chave in ordem:
        if chave.startswith("e:"):
            coleta = "c:" + chave[2:]
            if coleta in pos and pos[coleta] > pos[chave]:
                raise ValueError("Mantenha a coleta antes da entrega de cada frete.")
    return [fretes[k] for k in ordem]


class _SemRedirecionar(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _numero(x):
    if type(x) not in (float, int) or not math.isfinite(x) or x < 0:
        raise ValueError()
    return float(x)


def _coordenada(lon, lat):
    if not (-180 <= lon <= 180 and -90 <= lat <= 90):
        raise ValueError()
    return round(float(lon), 6), round(float(lat), 6)


def _requisicao(chave, servico, params, corpo=None):
    global _proxima
    if not chave:
        raise Indisponivel("O serviço de mapas ainda não foi configurado.")
    hosts = {"busca": "api.geoapify.com/v1/geocode/search", "rota": "api.geoapify.com/v1/routing",
             "mapa": "maps.geoapify.com/v1/staticmap"}
    url = "https://" + hosts[servico] + "?" + parse.urlencode(dict(params, apiKey=chave))
    dados = json.dumps(corpo, allow_nan=False).encode() if corpo else None
    if dados and len(dados) > 4500000:
        raise Indisponivel("Trajeto muito longo para desenhar. Consulte por trechos.")
    req = request.Request(url, data=dados, headers={"Content-Type": "application/json",
                                                   "User-Agent": "FAEG-Logistica/1.3.10"})
    with _trava:
        pausa = _proxima - time.monotonic()
        if pausa > 0:
            time.sleep(pausa)
        _proxima = time.monotonic() + .27
    try:
        with request.build_opener(_SemRedirecionar()).open(req, timeout=20 if servico == "mapa" else 12) as resposta:
            conteudo = resposta.read(8_000_001)
        if len(conteudo) > 8_000_000:
            raise ValueError()
        if servico == "mapa":
            with Image.open(BytesIO(conteudo), formats=["PNG"]) as img:
                if img.size != (960, 560):
                    raise ValueError()
                img.verify()
            return conteudo
        return json.loads(conteudo)
    except error.HTTPError as exc:
        if exc.code == 429:
            raise Indisponivel("Limite de consultas atingido. Tente mais tarde ou use a simulação manual.") from None
        if exc.code in (401, 403):
            raise Indisponivel("Acesso aos mapas indisponível. Solicite a revisão da configuração.") from None
        raise Indisponivel("Não foi possível consultar o percurso. Confira os pontos e o veículo.") from None
    except Exception:
        raise Indisponivel("Serviço de mapas indisponível. Tente novamente ou use a simulação manual.") from None


def localizar(chave, texto):
    revisar([texto, texto])
    resposta = _requisicao(chave, "busca", dict(text=texto, filter="countrycode:br",
                           bias="countrycode:br", lang="pt", format="json", limit=4))
    try:
        opcoes = {}
        for item in resposta["results"]:
            if item.get("country_code") != "br" or not item.get("formatted"):
                continue
            lon, lat = _coordenada(item["lon"], item["lat"])
            if -35 <= lat <= 6 and -75 <= lon <= -32:
                opcoes.setdefault((lon, lat), Ponto(str(item["formatted"])[:320], lat, lon,
                                                   item.get("result_type", ""),
                                                   str(item.get("city") or item.get("town") or ""),
                                                   str(item.get("state_code") or ""),
                                                   str(item.get("housenumber") or "")))
        return tuple(opcoes.values())
    except (ValueError, KeyError, TypeError, AttributeError, OverflowError):
        raise Indisponivel("Resposta de endereço incompleta. Revise o ponto.") from None


def interpretar(resposta, criterio, pontos):
    try:
        feat = resposta["features"][0]
        p, geo = feat["properties"], feat["geometry"]
        if (geo["type"] != "MultiLineString" or len(p["legs"]) != len(pontos)-1
                or len(geo["coordinates"]) != len(p["legs"])
                or [x["original_index"] for x in p["waypoints"]] != list(range(len(pontos)))):
            raise ValueError()
        trechos = tuple((_numero(a["distance"])/1000, math.ceil(_numero(a["time"])/60)) for a in p["legs"])
        linhas = tuple(tuple(_coordenada(x, y) for x, y in l) for l in geo["coordinates"])
        if any(len(l) < 2 for l in linhas):
            raise ValueError()
        km = _numero(p["distance"]) / 1000
        minutos = math.ceil(_numero(p["time"])/60)
        if not (km and minutos) or abs(sum(d for d, t in trechos) - km) > .1:
            raise ValueError()
        return Caminho(criterio, km, minutos, trechos, linhas)
    except (ValueError, KeyError, TypeError, IndexError, OverflowError):
        raise Indisponivel("Trajeto incompleto para esses pontos. Confira o acesso rodoviário.") from None


def _locais(pontos, perfil):
    if perfil not in PERFIS or not 2 <= len(pontos) <= LIMITE:
        raise ValueError("Confira as paradas e o perfil de veículo.")
    if any((a.lat, a.lon) == (b.lat, b.lon) for a, b in zip(pontos, pontos[1:])):
        raise ValueError("Há pontos consecutivos iguais. Confira o endereço ou separe os trechos.")
    return "|".join(f"{p.lat:.6f},{p.lon:.6f}" for p in pontos)


def caminho_unico(chave, pontos, perfil, criterio="balanced"):
    """Só uma rota para a prévia. O comparativo completo continua na ficha."""
    locais = _locais(pontos, perfil)
    if criterio not in CRITERIOS:
        raise ValueError("Critério de trajeto desconhecido.")
    resp = _requisicao(chave, "rota", dict(waypoints=locais, mode=perfil, type=criterio,
            lang="pt", units="metric", format="geojson", traffic="approximated", optimize_stops="false"))
    return interpretar(resp, criterio, pontos)


def alternativas(chave, pontos, perfil):
    opcoes, falhas = [], []
    for criterio, nome in CRITERIOS.items():
        try:
            caminho = caminho_unico(chave, pontos, perfil, criterio)
        except Indisponivel as exc:
            falhas.append(f"{nome} · {exc}")
            if str(exc).startswith(("Limite", "Acesso")):
                break
            continue
        if not any(v.linhas == caminho.linhas for v in opcoes):
            opcoes.append(caminho)
    return opcoes, falhas


def _linha_mapa(linha, limite=180):
    """Reduzir só o desenho, preservando extremos e curvas de maior desvio."""
    if len(linha) <= limite:
        return linha
    escala = math.cos(math.radians(linha[0][1]))
    fila = []

    def dividir(inicio, fim):
        if fim <= inicio + 1:
            return
        x, y = linha[inicio]
        dx, dy = (linha[fim][0] - x) * escala, linha[fim][1] - y
        comprimento = dx*dx + dy*dy
        maior = 0.
        indice = None
        for i in range(inicio + 1, fim):
            a, b = (linha[i][0] - x) * escala, linha[i][1] - y
            t = min(1., max(0., (a*dx + b*dy) / comprimento)) if comprimento else 0.
            erro = (a-t*dx)**2 + (b-t*dy)**2
            if erro > maior:
                maior, indice = erro, i
        if indice is not None:
            heapq.heappush(fila, (-maior, indice, inicio, fim))

    escolhidos = [0, len(linha)-1]
    dividir(*escolhidos)
    while fila and len(escolhidos) < limite:
        _, i, inicio, fim = heapq.heappop(fila)
        escolhidos.append(i)
        dividir(inicio, i)
        dividir(i, fim)
    return tuple(linha[i] for i in sorted(escolhidos))


def imagem(chave, caminho, pontos):
    marcas = [dict(type="circle", text=str(i), size=36, contentsize=21, lat=p.lat, lon=p.lon,
                   color="#eb591e" if i == len(pontos) else "#123d60") for i, p in enumerate(pontos, 1)]
    linhas = [dict(type="polyline", value=[dict(lon=x, lat=y) for x, y in _linha_mapa(linha)],
                   linecolor="#1168b4", linewidth=6, lineopacity=.92) for linha in caminho.linhas]
    corpo = dict(style="osm-bright", width=960, height=560, format="png", geometries=linhas, markers=marcas)
    return _requisicao(chave, "mapa", {}, corpo)
