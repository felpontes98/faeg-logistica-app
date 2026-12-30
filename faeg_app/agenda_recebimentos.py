"""Previsão de cobrança por frete salvo. Não altera parcelas nem recebimentos."""
from dataclasses import dataclass
from datetime import date

from faeg_app.filtros import nome_cliente
from faeg_app.recebimentos import centavos


@dataclass(frozen=True)
class Parcela:
    id_viagem: int
    codigo: str
    frete: str
    cliente: str
    parcela: str
    vencimento: date | None
    aberto: int  # centavos
    situacao: str

    def linha(self):
        return {"Vencimento": self.vencimento, "Situação": self.situacao,
                "Aberto (R$)": self.aberto / 100, "Cliente": self.cliente,
                "Viagem": self.codigo, "ID Frete": self.frete, "Parcela": self.parcela}


def _previsoes(v, aberto):
    """A parcela declarada tem precedência. Não inferir a ordem de baixa."""
    contrato = centavos(v["receita_base"])
    planos = [(nome, v.get("data_prevista_" + campo), centavos(v.get("valor_" + campo)))
              for nome, campo in (("Adiantamento", "adiantamento"), ("Saldo", "saldo"))]
    previsto = sum(valor for _, _, valor in planos)
    if previsto == 0 and all(valor == 0 for _, _, valor in planos):
        return [("Sem previsão", None, aberto)]
    if previsto != contrato or any(valor < 0 for _, _, valor in planos):
        return [("Revisar previsão", None, aberto)]

    pendentes = []
    for nome, vencimento, valor in planos:
        pago = sum(centavos(r["valor"]) for r in v.get("recebimentos_ativos", [])
                   if r["parcela"] == nome)
        if valor > pago:
            pendentes.append((nome, vencimento, valor - pago))
    if sum(item[2] for item in pendentes) == aberto:
        return pendentes
    # Pagamento parcial sem vínculo explícito, inclusive um Pix compartilhado.
    # Uma única data restante permite mostrar o saldo sem decidir a parcela.
    if len(pendentes) == 1:
        return [(pendentes[0][0], pendentes[0][1], aberto)]
    if len(pendentes) == 2 and pendentes[0][1] == pendentes[1][1]:
        return [("Saldo conjunto", pendentes[0][1], aberto)]
    return [("Identificar pagamento", None, aberto)]


def montar_agenda(viagens, hoje):
    itens = []
    for v in viagens:
        aberto = centavos(v.get("saldo_a_receber"))
        if (v["status"] == "Cancelada" or v.get("financeiro_legado_ambiguo")
                or aberto <= 0 or v.get("excedente_recebido")):
            continue
        for parcela, dia, valor in _previsoes(v, aberto):
            if parcela in ("Identificar pagamento", "Revisar previsão"):
                situacao = "Conferir parcela"
            elif not dia:
                situacao = "Sem data"
            elif dia < hoje:
                situacao = "Vencido"
            elif dia == hoje:
                situacao = "Vence hoje"
            else:
                situacao = "A vencer"
            itens.append(Parcela(v["id_viagem"], v["codigo_viagem"], v["id_frete"],
                                 nome_cliente(v), parcela, dia, valor, situacao))
    return sorted(itens, key=lambda p: (p.vencimento or date.max, p.cliente.casefold(), p.id_viagem))
