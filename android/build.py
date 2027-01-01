"""Gera e verifica um APK de distribuição com JDK 17 e Android SDK 36."""
import os
import shutil
from pathlib import Path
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


def compilar():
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
    destino = ROOT / "build" / "FAEG-Logistica.apk"
    destino.parent.mkdir(exist_ok=True)

    with TemporaryDirectory(prefix="faeg-apk-") as pasta:
        tmp = Path(pasta)
        projeto = ROOT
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
    compilar()
