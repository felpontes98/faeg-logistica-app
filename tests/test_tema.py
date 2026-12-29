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
