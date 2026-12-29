"""Estado serializável de cada ponta da rota, sem dependências de tela ou banco."""
import re
from uuid import uuid4


ORIGEM, DESTINO = "rota_origem", "rota_destino"
VINCULO = {ORIGEM: "col_id", DESTINO: "ent_id"}
ROTULO = {ORIGEM: "Origem", DESTINO: "Destino"}
UFS = frozenset("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())
SEPARADOR = re.compile(r"→|->|(?<=\s)[xX](?=\s)")


def ler(origem, destino, resumo=""):
    """Retorna as pontas e, se não for possível separá-las, o histórico original."""
    a, b = (str(v or "").strip() for v in (origem, destino))
    if a or b or not (resumo or "").strip():
        return a, b, ""
    partes = [s.strip() for s in SEPARADOR.split(resumo)]
    if len(partes) == 2 and all(partes) and not any(
        s.casefold() in {"origem pendente", "destino pendente"} for s in partes
    ):
        return partes[0], partes[1], ""
    return "", "", resumo


def exibir(origem, destino, resumo=""):
    a, b, legado = ler(origem, destino, resumo)
    if not a and not b:
        return legado
    return f"{a or 'Origem pendente'} → {b or 'Destino pendente'}"


def sugestao(local):
    if not local:
        return "", "Selecione um local."
    cidade = str(local.get("cidade") or "").strip()
    uf = str(local.get("uf") or "").strip().upper()
    faltas = []
    if not cidade:
        faltas.append("cidade")
    if uf not in UFS:
        faltas.append("UF válida")
    if faltas:
        return "", "Confira " + " e ".join(faltas) + " no cadastro do local."
    return f"{cidade}/{uf}", ""


def estado(form, campo):
    return form.get("_rotas", {}).get(campo, {})


def _registrar(form, campo, novo):
    anterior = estado(form, campo)
    novo["revisao"] = anterior.get("revisao")
    if novo != anterior or not novo["revisao"]:
        novo["revisao"] = uuid4().hex
    form.setdefault("_rotas", {})[campo] = novo
    form[campo] = novo["texto"]


def atualizar(form, campo, local, versao):
    """Conferir o vínculo anterior antes de substituir ou limpar uma sugestão."""
    anterior = estado(form, campo)
    texto = form.get(campo) or ""
    id_anterior = form.get(VINCULO[campo]) or 0
    ident = local["id_local"] if local else 0
    cidade, falta = sugestao(local)
    automatico = (
        anterior.get("modo") == "automatico" and id_anterior
        and anterior.get("id") == id_anterior
        and anterior.get("ultimo_auto") == anterior.get("texto") == texto
    )
    livre = not texto and (anterior.get("modo") == "livre"
                           or (not anterior and not form.get("_rota_legada")))
    manual_legado = campo == ORIGEM and form.pop("_origem_manual", False)
    if campo == ORIGEM:
        form.pop("_origem_automatica", None)
    modo = "manual"
    decisao = ""
    ultimo = anterior.get("ultimo_auto", "")
    if not manual_legado and (automatico or livre):
        texto = cidade
        modo = "automatico" if cidade else "livre"
        ultimo = cidade or ultimo
        if (automatico and anterior.get("decisao") == "usar" and id_anterior == ident
                and anterior.get("versao") == versao):
            decisao = "usar"
    elif (anterior.get("modo") == "manual" and anterior.get("id") == id_anterior == ident
          and anterior.get("versao") == versao and anterior.get("texto") == texto
          and anterior.get("sugestao") == cidade):
        decisao = anterior.get("decisao", "")
    pendencia = falta or _conflito(texto, cidade, decisao)
    form[VINCULO[campo]] = ident
    _registrar(form, campo, dict(id=ident, versao=versao, modo=modo, texto=texto,
                                 ultimo_auto=ultimo, sugestao=cidade,
                                 pendencia=pendencia, decisao=decisao))


def _conflito(texto, cidade, decisao):
    if not texto.strip():
        return "Preencha o campo ou use a cidade do local."
    if texto != cidade and decisao != "manter":
        return "Confira a diferença entre sua rota e o cadastro."
    return ""


def editar(form, campo, texto):
    """Inclusive apagar e marcar como manual um texto idêntico à sugestão."""
    novo = estado(form, campo).copy()
    novo.update(modo="manual", texto=texto, decisao="")
    if novo.get("sugestao"):
        novo["pendencia"] = _conflito(texto, novo["sugestao"], "")
    _registrar(form, campo, novo)


def decidir(form, campo, revisao, acao):
    """Só aceitar um clique referente à comparação que o operador viu."""
    atual = estado(form, campo)
    if (not revisao or atual.get("revisao") != revisao or not atual.get("sugestao")
            or atual["id"] != form.get(VINCULO[campo]) or form.get(campo) != atual["texto"]):
        return False
    if acao == "proteger" and atual["modo"] == "automatico":
        editar(form, campo, atual["texto"])
    elif acao == "manter" and atual["modo"] == "manual" and atual["texto"].strip():
        _registrar(form, campo, dict(atual, decisao="manter", pendencia=""))
    elif acao == "usar" and atual["modo"] == "manual":
        cidade = atual["sugestao"]
        _registrar(form, campo, dict(atual, modo="automatico", texto=cidade,
                                     ultimo_auto=cidade, decisao="usar", pendencia=""))
    else:
        return False
    return True


def revisoes(form):
    return tuple(estado(form, c).get("revisao") for c in VINCULO)


def pendencias(form):
    faltas = []
    for campo, chave in VINCULO.items():
        e = estado(form, campo)
        if (not e.get("sugestao") or e.get("pendencia") or e.get("id") != form.get(chave)
                or e.get("texto") != form.get(campo) or not (form.get(campo) or "").strip()):
            faltas.append(ROTULO[campo])
    if form.get("_rota_legada"):
        faltas.append("Histórico")
    return faltas
