"""Mapa resumido de uma saída. Resultados privados e temporários nesta sessão."""
from dataclasses import dataclass
from html import escape
import re
import unicodedata

import streamlit as st

from faeg_app import mapas
from faeg_app.formatacao import numero
from faeg_app.mapas_ui import _id, _tempo


@dataclass(frozen=True)
class Previa:
    imagem: bytes
    km: float
    minutos: int
    aproximados: tuple


def _normalizar(texto):
    return unicodedata.normalize("NFKD", texto.casefold()).encode("ascii", "ignore").decode().strip()


def _candidatos(opcoes, rua):
    """Evitar que um homônimo de outro município vire uma rota."""
    campos = [c.strip() for c in rua.split(",")]
    if re.fullmatch(r"\d{5}-?\d{3}", campos[-1]):
        campos.pop()
    if len(campos) >= 3 and re.fullmatch("[A-Za-z]{2}", campos[-1]):
        cidade, uf = campos[-2:]
        opcoes = [p for p in opcoes if
                  (not p.uf or p.uf.upper().split("-")[-1] == uf.upper())
                  and _normalizar(p.cidade) == _normalizar(cidade)]
        opcoes.sort(key=lambda ponto: not ponto.uf)
    opcoes = [p for p in opcoes if p.tipo in ("building", "street", "amenity")]
    numero_rua = re.search(r",\s*(\d{1,6})(?:\s|,|$)", rua)
    if numero_rua:
        exatas = [p for p in opcoes if p.numero == numero_rua[1]]
        if exatas:
            return exatas
        return [p for p in opcoes if not p.numero]
    return opcoes


def _buscar(chave, rua):
    opcoes = _candidatos(mapas.localizar(chave, rua), rua)
    if opcoes:
        return opcoes
    # Um bairro, o CEP ou “s/n” pode impedir o reconhecimento da via.
    # Manter rua, número existente, cidade e UF. Nunca aceitar o centro da cidade.
    sem_cep = re.sub(r",\s*\d{5}-?\d{3}$", "", rua)
    partes = sem_cep.rsplit(",", 2)
    if len(partes) != 3 or not re.fullmatch("[a-zA-Z]{2}", partes[-1].strip()):
        return []
    via = re.sub(r"(?:,\s*s/?n\b|\s+-\s+).*", "", partes[0], flags=re.I)
    reduzida = ",".join([via, *partes[1:]])
    if reduzida == rua:
        return []
    return _candidatos(mapas.localizar(chave, reduzida), rua)


def _guardar(cache, chave, valor, limite):
    cache[chave] = valor
    if len(cache) > limite:
        del cache[next(iter(cache))]


def gerar(chave, ruas, perfil, locais):
    mapas.revisar(ruas)
    if perfil not in mapas.PERFIS:
        raise ValueError("Confira o perfil do veículo.")
    pontos, aproximados = [], []
    for i, rua in enumerate(ruas, 1):
        if rua not in locais:
            opcoes = _buscar(chave, rua)
            if not opcoes:
                raise ValueError(f"Ponto {i} não localizado. Revise o endereço em Ajustar roteiro.")
            _guardar(locais, rua, opcoes, 48)
        opcoes = locais[rua]
        ponto = opcoes[0]
        if (ponto.tipo == "street" or not ponto.cidade or not ponto.numero or
                any(abs(p.lat-ponto.lat) + abs(p.lon-ponto.lon) > .002 for p in opcoes[1:])):
            aproximados.append(i)
        pontos.append(ponto)
    via = mapas.caminho_unico(chave, pontos, perfil)
    dados = mapas.imagem(chave, via, pontos)
    return Previa(dados, via.km, via.minutos, tuple(aproximados))


def _chave():
    from streamlit.errors import StreamlitSecretNotFoundError

    try:
        return st.secrets.get("mapas", {}).get("geoapify", "")
    except StreamlitSecretNotFoundError:
        return ""


def _cabecalho(previa):
    resumo = f"{numero(previa.km, 1)} km · {_tempo(previa.minutos)}"
    st.html('<div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center;'
            'justify-content:space-between;color:var(--ink, #163650)"><b>Mapa do percurso</b>'
            '<span style="background:var(--cool, #e6f0f8);padding:5px 10px;border-radius:7px;'
            'font-size:13px;font-weight:650">' + escape(resumo) + '</span></div>')


def exibir(pontos, perfil, automatico):
    ruas = tuple(rua for _, rua in pontos)
    if len(ruas) < 2:
        st.caption("Uma parada. Abra o local no Google Maps.")
        return
    if len(ruas) > mapas.LIMITE:
        st.info(f"Acima de {mapas.LIMITE} pontos, use os trechos do Google Maps.")
        return
    chave = _chave()
    if not chave:
        st.info("Mapa interno indisponível. Use o Google Maps.")
        return
    estado = st.session_state
    escopo = _id(estado.get("_conta_faeg"), estado.get("_periodo_faeg"))
    if estado.get("_escopo_mapa") != escopo:
        estado["_escopo_mapa"] = escopo
        estado["_trajetos"] = {}
        estado["_locais_mapa"] = {}
    cache = estado["_trajetos"]
    codigo = _id(ruas, perfil)
    repetir = estado.pop("_repetir_mapa", None) == codigo
    if not automatico and not repetir and codigo not in cache:
        if not st.button("Ver mapa", key=codigo + "_ver", icon=":material/map:", width="stretch"):
            st.caption("O Geoapify recebe os endereços e o perfil escolhido.")
            return
    if codigo not in cache:
        try:
            with st.spinner("Traçando o percurso…"):
                previa = gerar(chave, ruas, perfil, estado["_locais_mapa"])
        except (mapas.Indisponivel, ValueError) as erro:
            _guardar(cache, codigo, str(erro), 4)
        else:
            _guardar(cache, codigo, previa, 4)
    previa = cache[codigo]
    if isinstance(previa, str):
        st.info(previa)
        if st.button("Tentar novamente", key=codigo + "_repetir"):
            cache.pop(codigo)
            estado["_locais_mapa"].clear()
            if not automatico:
                estado["_repetir_mapa"] = codigo
            st.rerun()
        return
    _cabecalho(previa)
    st.image(previa.imagem, width="stretch")
    if previa.aproximados:
        indices = ", ".join(map(str, previa.aproximados))
        st.caption(f"Localização aproximada nos pontos {indices}. Confira o acesso.")
    st.caption(f"{mapas.PERFIS[perfil]} · [Geoapify](https://www.geoapify.com/) · "
               "[© OpenStreetMap](https://www.openstreetmap.org/copyright)")
