"""Verificações dos recursos visuais distribuídos com o aplicativo."""

from base64 import b64decode
from pathlib import Path
import re

from faeg_app.theme import estilos


def test_fonte_incorporada_tem_licenca_e_nao_exige_rede():
    raiz = Path(__file__).resolve().parents[1]
    css = estilos()
    dados = re.search(r"data:font/woff2;base64,([A-Za-z0-9+/=]+)", css)
    assert dados and "@import" not in css and "https://" not in css
    fonte = b64decode(dados.group(1), validate=True)
    assert fonte.startswith(b"wOF2")
    assert fonte == (raiz / "assets" / "montserrat-latin.woff2").read_bytes()
    licenca = (raiz / "licenses" / "Montserrat-OFL.txt").read_text(encoding="utf-8")
    assert "SIL Open Font License" in licenca


def test_menu_tem_um_icone_distinto_por_etapa():
    icones = re.findall(
        r'stRadioGroup"\] > div:nth-child\((\d+)\),\s*\.fa-[\w-]+ \{ --simbolo: url\("([^"]+)"\)',
        estilos(),
    )
    assert [int(n) for n, _ in icones] == list(range(1, 12))
    assert len({svg for _, svg in icones}) == 11


def test_painel_tem_calendario_vetorial_local():
    from urllib.parse import unquote
    from xml.etree import ElementTree

    painel = (Path(__file__).resolve().parents[1] / "faeg_app" / "painel.py").read_text(encoding="utf-8")
    assert 'class="fa-solid fa-calendar-day" aria-hidden="true"' in painel
    regra = re.search(r'\.fa-calendar-day\s*\{[^}]*--simbolo:\s*url\("data:image/svg\+xml,([^"]+)"\)', estilos())
    assert regra
    svg = ElementTree.fromstring(unquote(regra[1]))
    assert svg.get("viewBox") == "0 0 24 24"
    assert svg.find("{http://www.w3.org/2000/svg}path").get("d")


def test_legenda_da_recuperacao_tem_contraste_com_a_barra_lateral():
    css = estilos()
    fundo = re.search(r"--navy:\s*#([0-9a-f]{6})", css)[1]
    legenda = re.search(
        r'\[data-testid="stSidebar"\] \.st-key-_auto_ativo \[data-testid="stWidgetLabel"\] p\s*\{\s*color:\s*#([0-9a-f]{6})',
        css,
    )[1]

    def luminancia(cor):
        canais = [v / 255 for v in bytes.fromhex(cor)]
        rgb = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in canais]
        return sum(k * v for k, v in zip((.2126, .7152, .0722), rgb))

    assert (luminancia(legenda) + .05) / (luminancia(fundo) + .05) >= 4.5
