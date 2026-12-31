"""Gera e verifica um APK de distribuição com JDK 17 e Android SDK 36."""
import os
import argparse
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent


def configurar(nome, padrao=None):
    valor = os.environ.get(nome) or padrao
    if not valor:
        raise SystemExit(f"Defina {nome} conforme android/README.md.")
    return Path(valor).resolve(strict=True)


def executar(*args, segredo=False, projeto=ROOT):
    env = os.environ.copy()
    if not segredo:
        env.pop("FAEG_KEYSTORE_PASSWORD", None)
    subprocess.run([str(x) for x in args], check=True, env=env, cwd=projeto)


def preparar_teste(pasta):
    """Cria fontes descartáveis com identidade e destino exclusivos do teste."""
    for parte in ("src", "res"):
        shutil.copytree(ROOT / parte, pasta / parte)
    shutil.copyfile(ROOT / "AndroidManifest.xml", pasta / "AndroidManifest.xml")

    def trocar(caminho, antes, depois):
        texto = caminho.read_text(encoding="utf-8")
        if texto.count(antes) != 1:
            raise ValueError("Revise os dados do instalador de teste.")
        caminho.write_text(texto.replace(antes, depois), encoding="utf-8", newline="\n")

    pacote = "io.github.felpontes98.faeglogistica"
    tela = next((pasta / "src").rglob("MainActivity.java"))
    trocar(tela, "package " + pacote + ";", "package " + pacote + ".teste;")
    trocar(tela, "https://faegsolucoes.streamlit.app/", "https://faegsolucoes.streamlit.app/?ambiente=teste")
    subpasta = tela.parent / "teste"
    subpasta.mkdir()
    tela.rename(subpasta / tela.name)
    trocar(pasta / "AndroidManifest.xml", f'"{pacote}"', f'"{pacote}.teste"')
    trocar(pasta / "AndroidManifest.xml", 'versionName="1.3.8"', 'versionName="1.3.8-teste"')
    recursos = pasta / "res/values/recursos.xml"
    trocar(recursos, "FAEG Logística", "FAEG Testes")
    trocar(recursos, "#0D263C", "#FFCD52")
    trocar(pasta / "res/drawable/faeg.xml", "#FF5828", "#102A40")
    trocar(pasta / "res/drawable/faeg.xml", "</vector>",
           '    <path android:fillColor="#102A40" android:pathData="M60,58h19v5h-7v15h-5v-15h-7Z"/>\n</vector>')


def compilar(teste=False):
    jdk = configurar("JAVA_HOME") / "bin"
    sdk = Path(os.environ.get("ANDROID_HOME", ""))
    ferramentas = configurar("FAEG_ANDROID_TOOLS", sdk / "build-tools/36.0.0")
    plataforma = configurar("FAEG_ANDROID_PLATFORM", sdk / "platforms/android-36")
    jar = plataforma / "android.jar"
    chave = configurar("FAEG_KEYSTORE")
    if chave.is_relative_to(ROOT.parent) or not os.environ.get("FAEG_KEYSTORE_PASSWORD"):
        raise SystemExit("Use uma chave fora do repositório e informe a senha pelo ambiente.")
    ext = ".exe" if os.name == "nt" else ""
    java = jdk / ("java" + ext)
    aapt = ferramentas / ("aapt2" + ext)
    assinar = ferramentas / "lib/apksigner.jar"
    destino = ROOT / "build" / ("FAEG-Testes.apk" if teste else "FAEG-Logistica.apk")
    destino.parent.mkdir(exist_ok=True)

    with TemporaryDirectory(prefix="faeg-apk-") as pasta:
        tmp = Path(pasta)
        projeto = tmp if teste else ROOT
        if teste:
            preparar_teste(projeto)
        classes, dex, gerado = tmp / "classes", tmp / "dex", tmp / "gerado"
        for diretorio in (classes, dex, gerado):
            diretorio.mkdir()
        recursos = tmp / "recursos.zip"
        base, alinhado, assinado = (tmp / nome for nome in ("base.apk", "alinhado.apk", "assinado.apk"))
        # Caminhos relativos para o AAPT2 aceitar pastas de projeto com acentos no Windows.
        executar(aapt, "compile", "--dir", "res", "-o", recursos, projeto=projeto)
        executar(aapt, "link", "-I", jar, "--manifest", "AndroidManifest.xml",
                 "--java", gerado, "-o", base, recursos, projeto=projeto)
        fontes = sorted((projeto / "src").rglob("*.java")) + sorted(gerado.rglob("*.java"))
        executar(jdk / ("javac" + ext), "--release", "8", "-encoding", "UTF-8",
                 "-classpath", jar, "-d", classes, *fontes)
        executar(java, "-cp", ferramentas / "lib/d8.jar", "com.android.tools.r8.D8",
                 "--release", "--min-api", "26", "--lib", jar, "--output", dex,
                 *sorted(classes.rglob("*.class")))
        with ZipFile(base, "a") as apk:
            apk.write(dex / "classes.dex", "classes.dex", compress_type=ZIP_DEFLATED)
        executar(ferramentas / ("zipalign" + ext), "-f", "4", base, alinhado)
        executar(java, "-jar", assinar, "sign", "--ks", chave, "--ks-key-alias", "faeg",
                 "--ks-pass", "env:FAEG_KEYSTORE_PASSWORD", "--v4-signing-enabled", "false",
                 "--out", assinado, alinhado, segredo=True)
        executar(java, "-jar", assinar, "verify", "--verbose", "--print-certs", assinado)
        executar(ferramentas / ("zipalign" + ext), "-c", "4", assinado)
        shutil.copyfile(assinado, destino)
    print(destino)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--teste", action="store_true")
    compilar(parser.parse_args().teste)
