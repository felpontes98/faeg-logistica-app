"""Validacoes da documentacao mantida pelo projeto FAEG.

Os testes examinam apenas os arquivos do repositorio; pacotes instalados
em ambientes virtuais nao fazem parte da documentacao do projeto.
A sintaxe Mermaid e validada estaticamente, sem simular a renderizacao web.
"""

import ast
import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^)]+)\)")
MERMAID = re.compile(r"^```mermaid\s*\n(.*?)^```\s*$", re.MULTILINE | re.DOTALL)
VALID_START = {"flowchart", "erDiagram", "classDiagram", "sequenceDiagram", "stateDiagram-v2"}


def _docs():
    """Documentação do projeto, sem percorrer dependências ou ambientes virtuais."""
    raiz = ROOT.glob("*.md")
    pasta_docs = (ROOT / "docs").rglob("*.md")
    github = (ROOT / ".github").rglob("*.md")
    return sorted({*raiz, *pasta_docs, *github, ROOT / "android/README.md"})


def test_links_markdown_locais_existentes():
    errors = []
    for doc in _docs():
        content = doc.read_text(encoding="utf-8")
        for link in LINK.findall(content):
            link = link.strip().strip("<>")
            if link.startswith(("https://", "http://", "mailto:", "#")):
                continue
            path = unquote(link.split("#", 1)[0])
            if path and not (doc.parent / path).exists():
                errors.append(f"{doc.relative_to(ROOT)}: {link}")
    assert not errors, "Referencias Markdown inexistentes:\n" + "\n".join(errors)


def test_mermaid_blocos_identificados_e_formato_conservador():
    count = 0
    for doc in _docs():
        content = doc.read_text(encoding="utf-8")
        assert content.count("```mermaid") == len(MERMAID.findall(content)), doc
        for diagram in MERMAID.findall(content):
            count += 1
            lines = [line.strip() for line in diagram.splitlines() if line.strip()]
            assert lines[0].split()[0] in VALID_START, (doc, lines[0])
            assert "PK,FK" not in diagram, f"Separar chaves com virgula e espaco: {doc}"
            for line in lines:
                assert line.count('"') % 2 == 0, (doc, line)
    assert count >= 10, f"Coleção de diagramas incompleta: {count}"


def _tabelas_orm():
    tree = ast.parse((ROOT / "database/models.py").read_text(encoding="utf-8"))
    tabelas = set()
    for clazz in tree.body:
        if isinstance(clazz, ast.ClassDef):
            for node in clazz.body:
                if isinstance(node, ast.Assign):
                    if any(isinstance(t, ast.Name) and t.id == "__tablename__" for t in node.targets):
                        tabelas.add(ast.literal_eval(node.value).upper())
    return tabelas


def test_der_cobre_todas_as_tabelas_orm():
    tabelas = _tabelas_orm()
    er = (ROOT / "docs/diagramas/entidade_relacionamento.md").read_text(encoding="utf-8")
    blocos = [m for m in MERMAID.findall(er) if m.lstrip().startswith("erDiagram")]
    cobertura = set()
    for bloco in blocos:
        cobertura.update(re.findall(r"^\s*([A-Z0-9_]+)\s*\{", bloco, flags=re.MULTILINE))

    assert tabelas, "Nenhuma tabela ORM encontrada em database/models.py"
    assert cobertura == tabelas, (
        f"DER com diferencas: faltantes={tabelas - cobertura}; "
        f"extras={cobertura - tabelas}"
    )


def test_estrutura_modular_e_pontos_de_entrada_documentados():
    assert (ROOT / "app.py").exists()
    assert len(list((ROOT / "faeg_app/pages").glob("etapa_*.py"))) == 11
    for doc in ("README.md", "SECURITY.md", "docs/README.md", "docs/diagramas/README.md"):
        assert (ROOT / doc).exists(), doc


def test_documentacao_descreve_fluxo_atual_e_modelo_de_dados():
    """A contagem publicada deve acompanhar as tabelas mapeadas."""
    guia = (ROOT / "docs/guia_preenchimento_operacional.md").read_text(encoding="utf-8")
    requisitos = (ROOT / "docs/requisitos.md").read_text(encoding="utf-8")
    assert "RF-54" in requisitos and "Edicoes_Despesas" in guia
    tabelas = _tabelas_orm()
    for nome in ("README.md", "docs/README.md", "docs/diagramas/README.md"):
        texto = (ROOT / nome).read_text(encoding="utf-8")
        assert f"{len(tabelas)} tabelas ORM" in texto, nome
    banco = (ROOT / "docs/arquitetura_banco.md").read_text(encoding="utf-8")
    inventario = re.findall(r"^\| `([a-z_]+)` \|", banco, re.MULTILINE)
    assert len(inventario) == len(tabelas)
    assert {nome.upper() for nome in inventario} == tabelas
    assert "Etapa 2" in guia and "Etapa 8" in guia
    assert "RF-51" in requisitos and "rascunhos" in requisitos.lower()


def test_documentacao_da_versao_e_dos_requisitos():
    from faeg_app.versao import identificacao

    versao = identificacao().split(" · ")[1]
    historico = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    versoes = re.findall(r"^## (v\d+\.\d+\.\d+) ", historico, re.M)
    assert versoes and versoes[0] == versao
    assert len(set(versoes)) == len(versoes)
    assert versao in (ROOT / "README.md").read_text(encoding="utf-8")
    requisitos = (ROOT / "docs/requisitos.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| (RF-\d+) \|", requisitos, re.M)
    assert ids == [f"RF-{n:02}" for n in range(1, len(ids) + 1)]
    matriz = (ROOT / "docs/rastreabilidade.md").read_text(encoding="utf-8")
    plano = (ROOT / "docs/plano_testes.md").read_text(encoding="utf-8")
    for doc in (matriz, plano):
        cobertos = set()
        for linha in doc.splitlines():
            if not linha.startswith("| "):
                continue
            for inicio, fim in re.findall(r"RF-(\d+)(?:[–-](?:RF-)?(\d+))?", linha):
                cobertos.update(range(int(inicio), int(fim or inicio) + 1))
        assert set(range(1, len(ids) + 1)) <= cobertos
    for linha in matriz.splitlines():
        if linha.startswith("| RF-") and "TI-" in linha:
            for teste in re.findall(r"TI-\d+", linha):
                assert f"| {teste} |" in plano
    for nome in re.findall(r"`(test_[a-z0-9_]+\.py)`", matriz):
        assert (ROOT / "tests" / nome).is_file()


def test_diagramas_sequencia_com_blocos_balanceados_e_mensagens_validas():
    """Evita separadores em mensagens e estruturas condicionais incompletas."""
    doc = ROOT / "docs/diagramas/sequencias.md"
    texto = doc.read_text(encoding="utf-8")
    blocos = [b for b in MERMAID.findall(texto) if b.lstrip().startswith("sequenceDiagram")]
    assert len(blocos) >= 3
    for bloco in blocos:
        profundidade = 0
        for linha in (l.strip() for l in bloco.splitlines()):
            if not linha or linha == "sequenceDiagram":
                continue
            assert ";" not in linha, (doc, linha)
            if linha.startswith(("alt ", "opt ", "loop ", "par ", "critical ")):
                profundidade += 1
            elif linha.startswith(("else ", "and ", "option ")):
                assert profundidade > 0, (doc, linha)
            elif linha == "end":
                profundidade -= 1
                assert profundidade >= 0, (doc, linha)
        assert profundidade == 0, doc
