"""Uma seleção para o Painel Geral, o resumo na tela e todas as páginas do PDF."""
from dataclasses import dataclass
from datetime import date, timedelta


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


DATAS = {"data_operacao": "Operação", "data_coleta": "Coleta",
         "data_entrega": "Entrega", "vencimento": "Vencimento", "movimento": "Movimento"}


@dataclass(frozen=True)
class Periodo:
    campo: str = "data_operacao"
    inicio: date | None = None
    fim: date | None = None
    sem_data: bool = False

    def __post_init__(self):
        if self.campo not in DATAS:
            raise ValueError("Data de referência desconhecida.")
        if (self.inicio is None) != (self.fim is None):
            raise ValueError("Informe o início e o fim do período.")
        if self.inicio and (self.inicio > self.fim or self.sem_data):
            raise ValueError("Confira as datas de início e fim.")

    def inclui(self, registro):
        dia = registro.get(self.campo)
        if self.sem_data:
            return dia is None
        return self.inicio is None or (dia is not None and self.inicio <= dia <= self.fim)

    @property
    def descricao(self):
        texto = "sem data" if self.sem_data else "todo o período"
        if self.inicio:
            texto = f"{self.inicio:%d/%m/%Y} a {self.fim:%d/%m/%Y}"
        return f"{DATAS[self.campo]}: {texto}"


def intervalos(hoje):
    primeiro = hoje.replace(day=1)
    anterior = primeiro - timedelta(days=1)
    proximo = (primeiro + timedelta(days=32)).replace(day=1)
    return {
        "Hoje": (hoje, hoje),
        "Este mês": (primeiro, proximo - timedelta(days=1)),
        "Mês anterior": (anterior.replace(day=1), anterior),
        "Últimos 30 dias": (hoje - timedelta(days=29), hoje),
        "Próximos 7 dias (inclui hoje)": (hoje, hoje + timedelta(days=6)),
    }


def despesas_da_selecao(viagens, despesas):
    ids = {v["id_viagem"] for v in viagens if v.get("id_viagem") is not None}
    codigos = {v["codigo_viagem"] for v in viagens if v.get("codigo_viagem")}
    return [d for d in despesas if d.get("Situação") != "Cancelada"
            and (d["_id_viagem"] in ids if "_id_viagem" in d else d.get("Código Viagem") in codigos)]


@dataclass(frozen=True)
class FiltrosPainel:
    operacao: str = "Todas"
    tipo: str = "Todos"
    cliente: int | str | None = None
    financeiro: str = "Todas"
    rotulo: str | None = None
    periodo: Periodo = Periodo()

    def selecionar(self, viagens, despesas):
        filtradas = [v for v in viagens if
                     self.periodo.inclui(v)
                     and (self.operacao == "Todas" or v["status"] == self.operacao)
                     and (self.tipo == "Todos" or v["tipo_viagem"] == self.tipo)
                     and (self.cliente is None or chave_cliente(v) == self.cliente)
                     and (self.financeiro == "Todas" or situacao_financeira(v) == self.financeiro)]
        return filtradas, despesas_da_selecao(filtradas, despesas)

    @property
    def descricao(self):
        cliente = " ".join((self.rotulo or str(rotulo_cliente(self.cliente))).split())
        return (f"Situação: {self.operacao} | Tipo: {self.tipo} | Financeiro: {self.financeiro} | "
                f"{self.periodo.descricao} | Cliente: {cliente}")
