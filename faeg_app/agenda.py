"""Validação local de horários. Não infere datas nem altera a ficha."""
from dataclasses import dataclass
from datetime import time
import re
import unicodedata


# Mesma representação ao abrir um frete e ao construir os dados para gravação.
ATRIBUTOS = {
    "data_coleta": "data_coleta",
    "hora_plan_col": "hora_planejada_coleta",
    "hora_real_col": "hora_real_coleta",
    "data_entrega": "data_entrega",
    "hora_plan_ent": "hora_planejada_entrega",
    "hora_real_ent": "hora_real_entrega",
    "janela_entrega_inicio": "janela_entrega_inicio",
    "janela_entrega_fim": "janela_entrega_fim",
}


def carregar(viagem=None):
    return {campo: getattr(viagem, atributo, None) for campo, atributo in ATRIBUTOS.items()}


def para_viagem(form):
    return {atributo: form.get(campo) for campo, atributo in ATRIBUTOS.items()}


@dataclass(frozen=True)
class Alerta:
    codigo: str
    etapa: int
    texto: str
    bloqueia: bool = False


def hora(valor):
    return valor.isoformat(timespec="seconds" if valor.second or valor.microsecond else "minutes")


# Só interpretar a expressão inteira. Uma condição por dia da semana, por
# exemplo, não é uma restrição diária e exige a leitura do texto original.
_HORA = r"([01]?\d|2[0-3])(?::([0-5]\d)|h([0-5]\d)?)"
_PREFIXO = r"(?:(?:entrada|entrega|coleta|recebimento|atendimento|portaria)\s+)?(?:apenas\s+)?"
_ATE = re.compile(_PREFIXO + r"ate (?:as )?" + _HORA)
_APOS = re.compile(_PREFIXO + r"a partir (?:das|de) " + _HORA)
_FAIXA = re.compile(_PREFIXO + r"(?:das? )?" + _HORA + r"\s*(?:as|a|ate|[-–])\s*" + _HORA)


def _horario(grupos):
    h, m, mh = grupos
    return time(int(h), int(m or mh or 0))


@dataclass(frozen=True)
class Expediente:
    abertura: time = time.min
    fechamento: time = time.max

    def descricao(self):
        if self.abertura == time.min:
            return f"até {hora(self.fechamento)}"
        if self.fechamento == time.max:
            return f"a partir de {hora(self.abertura)}"
        return f"das {hora(self.abertura)} às {hora(self.fechamento)}"


def interpretar(texto):
    """None indica ausência de limite explícito. Texto desconhecido requer conferência."""
    limpo = " ".join((texto or "").casefold().split()).rstrip(".")
    normal = "".join(c for c in unicodedata.normalize("NFD", limpo) if not unicodedata.combining(c))
    if normal in ("", "nao ha restricao", "sem restricao", "24h", "24 horas"):
        return None
    if m := _ATE.fullmatch(normal):
        return Expediente(fechamento=_horario(m.groups()))
    if m := _APOS.fullmatch(normal):
        return Expediente(abertura=_horario(m.groups()))
    if m := _FAIXA.fullmatch(normal):
        inicio, fim = _horario(m.groups()[:3]), _horario(m.groups()[3:])
        if inicio < fim:
            return Expediente(inicio, fim)
    raise ValueError("Restrição sem intervalo diário inequívoco")


def _sequencia(form):
    coleta, entrega = form.get("data_coleta"), form.get("data_entrega")
    if coleta is None or entrega is None:
        for etapa, data, sufixo, nome in ((5, coleta, "col", "coleta"), (6, entrega, "ent", "entrega")):
            campos = [f"hora_plan_{sufixo}", f"hora_real_{sufixo}"]
            if etapa == 6:
                campos.extend(("janela_entrega_inicio", "janela_entrega_fim"))
            conclusao = form.get("status_viagem") == "Concluída"
            if data is None and (conclusao or any(form.get(c) is not None for c in campos)):
                yield Alerta("sem_data", etapa, f"Informe a data de {nome} para conferir a sequência.", conclusao)
        return
    if entrega < coleta:
        yield Alerta("datas", 6, f"A entrega em {entrega:%d/%m/%Y} é anterior à coleta em "
                     f"{coleta:%d/%m/%Y}. Confira as datas nas etapas 5 e 6.", True)
        return
    if entrega > coleta:
        return
    for tipo, label in (("plan", "planejada"), ("real", "real")):
        a, b = form.get(f"hora_{tipo}_col"), form.get(f"hora_{tipo}_ent")
        if a is not None and b is not None and b < a:
            yield Alerta(f"ordem_{tipo}", 6, f"Entrega {label} às {hora(b)} antes da coleta "
                         f"{label} às {hora(a)} em {coleta:%d/%m/%Y}. Confira a data e os horários.", True)


def _portaria(form, etapa, local, janela):
    if not local:
        return
    nome, sufixo = ("Coleta", "col") if etapa == 5 else ("Entrega", "ent")
    try:
        limite = interpretar(local.get("restricao_horario"))
    except ValueError:
        yield Alerta("conferir_portaria", etapa, f"{nome} · confirme com a portaria a restrição "
                     "do cadastro. O texto não define uma faixa diária única.")
        return
    if not limite:
        return
    if janela:
        inicio, fim = janela
        comum_inicio = max(inicio, limite.abertura)
        comum_fim = min(fim, limite.fechamento)
        if comum_inicio > comum_fim:
            yield Alerta("sem_intersecao", 6, f"A janela de {hora(inicio)} a {hora(fim)} não coincide "
                         f"com a portaria, que recebe {limite.descricao()}. Revise o agendamento.")
        elif (inicio, fim) != (comum_inicio, comum_fim):
            faixa = (f"às {hora(comum_inicio)}" if comum_inicio == comum_fim else
                     f"de {hora(comum_inicio)} a {hora(comum_fim)}")
            yield Alerta("parcial", 6, f"A portaria cobre só parte da janela. Horário em comum {faixa}.")
    for tipo, label in (("plan", "planejada"), ("real", "real")):
        valor = form.get(f"hora_{tipo}_{sufixo}")
        if valor is not None and not limite.abertura <= valor <= limite.fechamento:
            yield Alerta(f"portaria_{tipo}", etapa, f"{nome} {label} às {hora(valor)} fora do horário "
                         f"da portaria. Atendimento {limite.descricao()}.")


def validar(form, coleta=None, entrega=None):
    """Erros estruturais impedem concluir. Desvios operacionais geram avisos."""
    alertas = list(_sequencia(form))
    inicio, fim = form.get("janela_entrega_inicio"), form.get("janela_entrega_fim")
    janela = None
    if (inicio is None) != (fim is None):
        faltante = "início" if inicio is None else "fim"
        alertas.append(Alerta("incompleta", 6, f"Informe o {faltante} da janela de entrega "
                              "ou deixe os dois campos vazios.", True))
    elif inicio is not None:
        if fim <= inicio:
            alertas.append(Alerta("intervalo", 6, "O fim da janela deve ser posterior ao início "
                                  "no mesmo dia. Confira os horários.", True))
        else:
            janela = (inicio, fim)
            for tipo, label in (("plan", "planejada"), ("real", "real")):
                valor = form.get(f"hora_{tipo}_ent")
                if valor is not None and not inicio <= valor <= fim:
                    alertas.append(Alerta(f"janela_{tipo}", 6, f"Entrega {label} às {hora(valor)} "
                                          f"fora da janela contratada de {hora(inicio)} a {hora(fim)}."))
            if (form.get("data_coleta") is not None and form["data_coleta"] == form.get("data_entrega")
                    and form.get("hora_plan_col") is not None and fim < form["hora_plan_col"]):
                alertas.append(Alerta("janela_antes", 6, "A janela termina antes da coleta planejada. "
                                      "Confira a data ou o agendamento."))
    alertas.extend(_portaria(form, 5, coleta, None))
    alertas.extend(_portaria(form, 6, entrega, janela))
    return alertas


def conferir_locais(form, locais):
    por_id = {l["id_local"]: l for l in locais}
    return validar(form, por_id.get(form.get("col_id")), por_id.get(form.get("ent_id")))
