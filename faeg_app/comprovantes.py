"""Conferir em memória. O nome original não é usado para salvar ou baixar o arquivo."""
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import warnings

from faeg_app.gravacao import Conflito

LIMITE = 5 * 1024 * 1024
FORMATOS = {"application/pdf": "pdf", "image/jpeg": "jpg", "image/png": "png"}


@dataclass(frozen=True)
class Comprovante:
    tipo: str
    resumo: str
    dados: bytes


def validar(nome, dados):
    if not isinstance(dados, bytes) or not 0 < len(dados) <= LIMITE:
        raise Conflito("Escolha um comprovante de até 5 MB que não esteja vazio.")
    ext = Path(nome).suffix.lower()
    if ext not in (".pdf", ".jpg", ".jpeg", ".png"):
        raise Conflito("Use PDF, JPG ou PNG.")
    try:
        if ext == ".pdf":
            from pypdf import PdfReader
            if not dados.startswith(b"%PDF-") or not dados.rstrip().endswith(b"%%EOF"):
                raise ValueError
            doc = PdfReader(BytesIO(dados), strict=True)
            if doc.is_encrypted or not 1 <= len(doc.pages) <= 20:
                raise Conflito("Use um PDF sem senha com até 20 páginas.")
            if any(k in doc.root_object for k in ("/OpenAction", "/AA", "/AcroForm")) or any(
                k in doc.root_object.get("/Names", {}) for k in ("/EmbeddedFiles", "/JavaScript")
            ):
                raise Conflito("Use um PDF simples, sem formulários ou anexos internos.")
            tipo = "application/pdf"
        else:
            from PIL import Image
            esperado = "PNG" if ext == ".png" else "JPEG"
            with warnings.catch_warnings():
                warnings.simplefilter("error", Image.DecompressionBombWarning)
                with Image.open(BytesIO(dados), formats=[esperado]) as img:
                    if img.width * img.height > 25000000 or getattr(img, "is_animated", False):
                        raise Conflito("Use uma imagem estática de até 25 megapixels.")
                    img.verify()
                with Image.open(BytesIO(dados), formats=[esperado]) as img:
                    img.load()
            tipo = Image.MIME[esperado]
    except Conflito:
        raise
    except Exception:
        raise Conflito("Não foi possível ler o comprovante. Confira o formato e o arquivo.") from None
    return Comprovante(tipo, sha256(dados).hexdigest(), dados)
