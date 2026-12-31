"""Regras de vínculo do frete. Trabalham apenas com a ficha e os cadastros fornecidos."""
import hashlib
import json
from uuid import uuid4

from faeg_app import rotas


CAMPOS = {
    "mot_id": "Motorista (etapa 1)",
    "vei_id": "Veículo (etapa 1)",
    "cli_id": "Contratante (etapa 3)",
    "col_id": "Coleta confirmada (etapa 5)",
    "ent_id": "Entrega (etapa 6)",
}
CAMPOS_LOCAL = (
    "id_local", "id_cliente", "nome_local", "tipo_instalacao", "cep",
    "endereco_completo", "cidade", "uf", "contato_portaria", "restricao_horario",
)


def catalogo(ctx):
    locais = {l["id_local"]: l for l in ctx.locais_db}
    return {
        "mot_id": {m["id_motorista"] for m in ctx.motoristas_db},
        "vei_id": {v["id_veiculo"] for v in ctx.veiculos_db},
        "cli_id": {c["id_cliente"] for c in ctx.clientes_db},
        "col_id": locais,
        "ent_id": locais,
    }


def versao(local):
    # Detectar alterações sem duplicar endereços e contatos no rascunho.
    valores = [local.get(k) for k in CAMPOS_LOCAL]
    return hashlib.sha256(json.dumps(valores, ensure_ascii=False).encode()).hexdigest()


def vinculados(form, locais):
    cliente = form.get("cli_id")
    return [l for l in locais if cliente and l.get("id_cliente") == cliente]


def renovar_contexto(form):
    form["_contexto_coleta"] = uuid4().hex


def atualizar_local(form, campo, local):
    rotas.atualizar(form, campo, local, versao(local) if local else "")


def retirar_coleta(form, *, revisar):
    anterior = form.get("col_id")
    if revisar and anterior:
        form.setdefault("_revisar", {})["col_id"] = anterior
    elif not revisar:
        form.get("_revisar", {}).pop("col_id", None)
    atualizar_local(form, rotas.ORIGEM, None)
    form.pop("_aceite_coleta", None)
    form["_buscar_coleta"] = not revisar
    renovar_contexto(form)


def trocar_cliente(form, cliente):
    if cliente != form.get("cli_id"):
        retirar_coleta(form, revisar=True)
        form.pop("_modelo_coleta", None)
        form["cli_id"] = cliente


def proposta(form, locais):
    if form.get("col_id") or form.get("_buscar_coleta"):
        return None
    opcoes = vinculados(form, locais)
    if len(opcoes) != 1:
        return None
    return (form["_contexto_coleta"], form["cli_id"], versao(opcoes[0]))


def registrar_coleta(form, local, *, unica=False, salva=False):
    """Marcar escolha direta, aceite de sugestão ou vínculo de viagem já salva."""
    renovar_contexto(form)
    if salva and form.get(rotas.ORIGEM):
        # Uma viagem salva não tem metadados que comprovem preenchimento automático.
        rotas.editar(form, rotas.ORIGEM, form[rotas.ORIGEM])
    atualizar_local(form, rotas.ORIGEM, local)
    form.pop("_modelo_coleta", None)
    form["_aceite_coleta"] = {
        "cliente": form.get("cli_id"), "local": versao(local), "unica": unica,
    }
    form.pop("_buscar_coleta", None)
    form.get("_revisar", {}).pop("col_id", None)


def escolher(form, locais, contexto, registro, *, unica=False):
    """Rejeitar eventos atrasados, inclusive após voltar ao cliente inicial."""
    if contexto != form.get("_contexto_coleta"):
        return False
    if unica and proposta(form, locais) != (contexto, form.get("cli_id"), registro):
        return False
    local = next((l for l in locais if versao(l) == registro), None)
    if local is None:
        return False
    registrar_coleta(form, local, unica=unica)
    return True


def aceite_valido(form, locais):
    aceite = form.get("_aceite_coleta") or {}
    local = locais.get(form.get("col_id"))
    return bool(
        local and aceite.get("cliente") == form.get("cli_id")
        and aceite.get("local") == versao(local)
        and (not aceite.get("unica") or vinculados(form, locais.values()) == [local])
    )


def revalidar(form, dados):
    """Tirar da seleção ativa apenas referências inválidas. Nunca substituir por posição."""
    if "_contexto_coleta" not in form:
        renovar_contexto(form)
    for campo in CAMPOS:
        atual = form.get(campo)
        if not atual:
            continue
        if atual not in dados[campo]:
            form.setdefault("_revisar", {})[campo] = atual
            if campo == "cli_id":
                trocar_cliente(form, 0)
            elif campo == "col_id":
                retirar_coleta(form, revisar=True)
            elif campo == "ent_id":
                atualizar_local(form, rotas.DESTINO, None)
            else:
                form[campo] = 0
        elif campo == "col_id" and not aceite_valido(form, dados["col_id"]):
            retirar_coleta(form, revisar=True)
        else:
            form.get("_revisar", {}).pop(campo, None)
    for campo, chave in rotas.VINCULO.items():
        atualizar_local(form, campo, dados[chave].get(form.get(chave)))
    return [campo for campo in CAMPOS if not form.get(campo)]
