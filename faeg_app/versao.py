"""Identificação do código em execução, inclusive em uma implantação sem .git."""
from functools import lru_cache
from hashlib import sha256
from pathlib import Path


@lru_cache(maxsize=1)
def identificacao():
    raiz = Path(__file__).resolve().parents[1]
    arquivos = [raiz / nome for nome in ("app.py", "requirements.txt", ".streamlit/config.toml",
                                         "assets/faeg_styles.html", "assets/logo_faeg.png",
                                         "assets/montserrat-latin.woff2", "assets/formatacao.js",
                                         "assets/celular.js", "assets/acesso.css", "assets/estrada.svg",
                                         "assets/google.png", "assets/google-sans.woff2",
                                         "assets/aparencia.css", "assets/aparencia.js",
                                         "static/logo_faeg.png", "static/rodape-claro.png", "static/rodape-escuro.png")]
    for pasta in ("faeg_app", "views", "database"):
        arquivos.extend(sorted((raiz / pasta).rglob("*.py"), key=lambda p: p.as_posix()))
    codigo = sha256()
    for arquivo in arquivos:
        codigo.update(arquivo.relative_to(raiz).as_posix().encode("utf-8") + b"\0")
        if arquivo.is_file():
            dados = arquivo.read_bytes()
            if arquivo.suffix not in {".png", ".woff2"}:
                dados = dados.replace(b"\r\n", b"\n")
            codigo.update(sha256(dados).digest())
    return "F03 · v1.3.11 · " + codigo.hexdigest()[:12]
