"""Contrato móvel sem navegador externo, credenciais ou conexão de produção."""
from pathlib import Path
import shutil
import subprocess
from xml.etree import ElementTree

import pytest

from faeg_app.theme import formatacao

RAIZ = Path(__file__).resolve().parents[1]
ANDROID = RAIZ / "android"
A = "{http://schemas.android.com/apk/res/android}"


def test_pacote_de_acesso_sem_permissoes_ou_links_de_entrada():
    manifesto = ElementTree.parse(ANDROID / "AndroidManifest.xml").getroot()
    assert manifesto.get("package") == "io.github.felpontes98.faeglogistica"
    assert int(manifesto.find("uses-sdk").get(A + "minSdkVersion")) == 26
    assert not any(tag.tag.startswith("uses-permission") for tag in manifesto)
    app = manifesto.find("application")
    assert app.get(A + "usesCleartextTraffic") == app.get(A + "allowBackup") == "false"
    assert [x.get(A + "name") for x in app.findall(".//action")] == ["android.intent.action.MAIN"]
    assert [x.get(A + "name") for x in app.findall(".//category")] == ["android.intent.category.LAUNCHER"]


def test_destino_android_unico_sem_repassar_dados_de_entrada():
    tela = next((ANDROID / "src").rglob("MainActivity.java")).read_text(encoding="utf-8")
    assert 'String URL = "https://faegsolucoes.streamlit.app/"' in tela
    assert "new Intent(Intent.ACTION_VIEW, Uri.parse(URL))" in tela
    assert "WebView" not in tela and "getIntent()" not in tela.split("private void abrir()")[1]
    assert "ActivityNotFoundException" in tela


def test_roteiro_celular_carregado_uma_vez_apos_mascaras():
    js = (RAIZ / "assets/celular.js").read_text(encoding="utf-8")
    assert formatacao().count(js) == 1 and formatacao().endswith(js)
    assert all(op not in js for op in ("requestSubmit(", ".submit(", "fetch(", "localStorage"))


@pytest.mark.skipif(not shutil.which("node"), reason="Node opcional para testar a interface")
def test_rotacao_preserva_dados_e_restaura_desktop():
    subprocess.run(["node", "tests/celular.cjs"], cwd=RAIZ, check=True, timeout=20)


def test_instaladores_coexistem(tmp_path):
    from android.build import preparar_teste
    preparar_teste(tmp_path)
    manifesto = ElementTree.parse(tmp_path / "AndroidManifest.xml").getroot()
    assert manifesto.get("package") == "io.github.felpontes98.faeglogistica.teste"
    assert not manifesto.findall("uses-permission")
    assert int(manifesto.get(A + "versionCode")) == 10308
    tela = next((tmp_path / "src").rglob("MainActivity.java")).read_text(encoding="utf-8")
    assert tela.count("https://") == 1 and "https://faegsolucoes.streamlit.app/?ambiente=teste" in tela
    assert "FAEG Testes" in (tmp_path / "res/values/recursos.xml").read_text(encoding="utf-8")
