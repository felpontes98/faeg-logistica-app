"""P04. Tratar separadamente o motorista, o local e a execução da coleta."""
from uuid import uuid4


PROPRIA = "propria"
TERCEIROS = "terceiros"
ROTULOS = {None: "A definir", PROPRIA: "Coleta própria", TERCEIROS: "Coleta de terceiros"}


def vinculo(motorista):
    return str((motorista or {}).get("vinculo") or "").strip()


def relacao_local(contratante, local, clientes):
    if not local:
        return "Local de coleta ainda não selecionado"
    empresa = local.get("id_cliente")
    if not empresa:
        return "Local independente ou sem empresa vinculada"
    if empresa not in clientes:
        return "Empresa vinculada ao local indisponível"
    if not contratante or contratante not in clientes:
        return "Contratante ainda não selecionado"
    if empresa == contratante:
        return "Local vinculado ao contratante"
    return "Local vinculado a outra empresa"


def valido(tipo):
    return tipo is None or tipo in (PROPRIA, TERCEIROS)


def rotulo(tipo):
    return ROTULOS[tipo] if valido(tipo) else "Revisar na etapa 5"


def revisao(form):
    """Cada ficha aberta tem seu próprio controle, mesmo entre fretes do mesmo ciclo."""
    if not form.get("_revisao_execucao"):
        form["_revisao_execucao"] = uuid4().hex
    return form["_revisao_execucao"]


def escolher(form, versao, tipo):
    """Só decisão explícita no frete ativo. Não consultar motorista ou local."""
    if not versao or versao != form.get("_revisao_execucao") or not valido(tipo):
        return False
    form["execucao_coleta"] = tipo
    form["_revisao_execucao"] = uuid4().hex
    return True
