"""Iniciar uma ficha a partir de uma lista explícita de campos recorrentes."""
import re

from database.models import Viagem
from faeg_app import rotas, vinculos


def revisar_local(local):
    faltas = []
    endereco = (local.get("endereco_completo") or "").strip()
    if not endereco:
        faltas.append("logradouro e número")
    elif not re.search(r"(?:^|[,\s])(?:\d+[A-Za-z]?|s/?n)\b", endereco, re.I):
        faltas.append("número ou indicação sem número")
    if not (local.get("cidade") or "").strip() or (local.get("uf") or "").upper() not in rotas.UFS:
        faltas.append("cidade e UF")
    if len(re.sub(r"\D", "", local.get("cep") or "")) != 8:
        faltas.append("CEP")
    if not (local.get("contato_portaria") or "").strip():
        faltas.append("contato da portaria")
    if not (local.get("restricao_horario") or "").strip():
        faltas.append("horário de atendimento")
    return faltas


def conferir_acesso(st, local):
    if local:
        faltas = revisar_local(local)
        if faltas:
            st.caption("Conferir no local #" + str(local["id_local"]) + " · " + ", ".join(faltas) + ".")
        st.caption("Confirme a entrada de carga e o tempo de atendimento. O CEP pode indicar outro acesso.")


def ler_modelo(db, ident):
    v = db.get(Viagem, ident)
    if not v or v.status_viagem == "Cancelada":
        raise ValueError("O frete foi cancelado ou não está disponível. Atualize as consultas.")
    if not v.financeiro_frete and (not v.ciclo or len(v.ciclo.viagens) > 1):
        raise ValueError("Confira o contratante do frete antes de usar este ciclo antigo como modelo.")
    cli = v.financeiro_frete.id_cliente if v.financeiro_frete else v.ciclo.id_cliente
    if not cli or not v.local_coleta or not v.local_entrega:
        raise ValueError("Confirme o contratante e os dois locais no cadastro atual.")
    def revisao(local):
        return vinculos.versao({k: getattr(local, k) for k in vinculos.CAMPOS_LOCAL})
    return dict(cli_id=cli, tipo_material=v.tipo_material or "", qt_volumes=int(v.qtde_volumes or 0),
                peso_kg=float(v.peso_bruto_kg or 0), volume_m3=float(v.volume_m3 or 0),
                tipo_frete=v.tipo_frete or "Dedicado", _modelo_coleta=revisao(v.local_coleta),
                _modelo_destino=revisao(v.local_entrega))


def preencher(form, modelo, clientes, locais):
    if modelo["cli_id"] not in {c["id_cliente"] for c in clientes}:
        raise ValueError("Contratante indisponível. Selecione novamente os cadastros.")
    atuais = {vinculos.versao(l): l for l in locais}
    if any(modelo[k] not in atuais for k in ("_modelo_destino", "_modelo_coleta")):
        raise ValueError("Os locais mudaram. Revise as referências antes de usar o modelo.")
    for k in ("cli_id", "tipo_material", "qt_volumes", "peso_kg", "volume_m3", "tipo_frete", "_modelo_coleta"):
        form[k] = modelo[k]
    vinculos.atualizar_local(form, rotas.DESTINO, atuais[modelo["_modelo_destino"]])
