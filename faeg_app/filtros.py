"""Uma seleção para o Painel Geral, o resumo na tela e todas as páginas do PDF."""
from dataclasses import dataclass


def situacao_financeira(viagem):
    return viagem.get("financeiro") or "Sem recebimento"


def chave_cliente(viagem):
    codigo = viagem.get("id_cliente")
    return codigo if codigo is not None else viagem["cliente"]


def nome_cliente(viagem):
    codigo = viagem.get("id_cliente")
    return f"#{codigo} · {viagem['cliente']}" if codigo is not None else viagem["cliente"]


def clientes_sem_margem(viagens):
    """Não estimar margem de grupos com ciclo sem rateio ou legado ambíguo."""
    return {chave_cliente(v) for v in viagens
            if v["tipo_viagem"] == "Ciclo" or v["financeiro_legado_ambiguo"]}


def rotulo_cliente(cliente):
    if cliente is None:
        return "Todos"
    return "Todos (cliente)" if cliente == "Todos" else cliente


@dataclass(frozen=True)
class FiltrosPainel:
    operacao: str = "Todas"
    tipo: str = "Todos"
    cliente: int | str | None = None
    financeiro: str = "Todas"
    rotulo: str | None = None

    def selecionar(self, viagens, despesas):
        filtradas = [v for v in viagens if
                     (self.operacao == "Todas" or v["status"] == self.operacao)
                     and (self.tipo == "Todos" or v["tipo_viagem"] == self.tipo)
                     and (self.cliente is None or chave_cliente(v) == self.cliente)
                     and (self.financeiro == "Todas" or situacao_financeira(v) == self.financeiro)]
        codigos = {v["codigo_viagem"] for v in filtradas if v.get("codigo_viagem")}
        gastos = [d for d in despesas if d.get("Situação") != "Cancelada"
                  and d.get("Código Viagem") in codigos]
        return filtradas, gastos

    @property
    def descricao(self):
        cliente = " ".join((self.rotulo or str(rotulo_cliente(self.cliente))).split())
        return (f"Operação: {self.operacao} | Tipo: {self.tipo} | Financeiro: {self.financeiro} | "
                f"Cliente: {cliente}")
