"""Simulação de uma saída física com inserção de uma coleta e uma entrega."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from math import ceil, isfinite

from faeg_app.recebimentos import centavos


@dataclass(frozen=True)
class Parada:
    pedido: str
    coleta: bool
    kg: float
    m3: float
    minutos: int
    inicio: datetime | None = None
    limite: datetime | None = None

    @property
    def chave(self):
        return ("Coletar " if self.coleta else "Entregar ") + self.pedido


@dataclass(frozen=True)
class Trecho:
    km: float
    minutos: int
    pedagio: float = 0


@dataclass(frozen=True)
class Parametros:
    partida: datetime
    capacidade: float
    volume: float
    rendimento: float
    diesel: float
    desgaste: float
    hora: float
    retorno: bool = False
    extras: float = 0


@dataclass(frozen=True)
class Percurso:
    ordem: tuple
    km: float
    vazio: float
    fim: datetime
    litros: float
    custo: int
    detalhes: tuple
    pedagios: int
    espera: int


def opcoes(fixas, novo, travadas=0):
    """A sequência antiga é preservada. O prefixo travado é intocável."""
    if not 0 <= travadas <= len(fixas):
        raise ValueError("Confira a quantidade de paradas travadas.")
    fixas = tuple(fixas)
    coleta, entrega = novo
    if not coleta.coleta or entrega.coleta or entrega.pedido != coleta.pedido:
        raise ValueError("Confira a coleta e a entrega do pedido.")
    for i in range(travadas, len(fixas) + 1):
        for j in range(i, len(fixas) + 1):
            yield fixas[:i] + (coleta,) + fixas[i:j] + (entrega,) + fixas[j:]


def pares(ordem, retorno):
    pontos = ["Partida"] + [s.chave for s in ordem]
    if retorno and ordem:
        pontos.append("Retorno")
    return list(zip(pontos, pontos[1:]))


def numero(valor, *, positivo=False):
    if valor is None or not isfinite(valor) or valor < 0 or (positivo and not valor):
        raise ValueError("Confira custos, tempos, distâncias e capacidades. Faltam dados válidos.")
    return Decimal(str(valor))


def _carga(ativos, p):
    kg, m3 = (sum((c[i] for c in ativos.values()), Decimal(0)) for i in (0, 1))
    for real, capacidade, unidade in ((kg, p.capacidade, "kg"), (m3, p.volume, "m³")):
        excesso = real - numero(capacidade, positivo=True)
        if excesso > 0:
            valor = f"{float(excesso):g}".replace(".", ",")
            raise ValueError(f"Excesso de {valor} {unidade} a bordo.")
    return float(kg), float(m3)


def simular(ordem, trechos, p, a_bordo=()):
    """Cada chave de parada é única, mesmo se os endereços coincidirem."""
    ativos = {s.pedido: (numero(s.kg, positivo=True), numero(s.m3, positivo=True)) for s in a_bordo}
    if len(ativos) != len(a_bordo) or any(s.coleta for s in a_bordo):
        raise ValueError("Confira a carga que já está a bordo.")
    kg, m3 = _carga(ativos, p)
    vistos = set(ativos)
    instante = p.partida
    km = vazio = pedagio = Decimal(0)
    espera = 0
    detalhes = []
    for n, chave in enumerate(pares(ordem, p.retorno)):
        t = trechos.get(chave)
        if t is None or any(x is None for x in (t.km, t.minutos, t.pedagio)):
            raise ValueError("Trecho incompleto · " + " → ".join(chave))
        if t.km and not t.minutos:
            raise ValueError("Informe o tempo de viagem até " + chave[1] + ".")
        distancia = numero(t.km)
        km += distancia
        if not ativos:
            vazio += distancia
        pedagio += numero(t.pedagio)
        numero(t.minutos)
        chegada = instante + timedelta(minutes=t.minutos)
        inicio = fim = chegada
        if n < len(ordem):
            s = ordem[n]
            numero(s.minutos)
            inicio = max(chegada, s.inicio or chegada)
            if s.limite and inicio > s.limite:
                atraso = ceil((inicio - s.limite).total_seconds() / 60)
                raise ValueError(f"{s.chave} · atraso de {atraso} min.")
            fim = inicio + timedelta(minutes=s.minutos)
            peso = (numero(s.kg, positivo=True), numero(s.m3, positivo=True))
            if s.coleta:
                if s.pedido in vistos:
                    raise ValueError("Coleta repetida na saída.")
                ativos[s.pedido] = peso
                vistos.add(s.pedido)
            elif ativos.pop(s.pedido, None) != peso:
                raise ValueError("Entrega sem coleta válida ou com carga divergente.")
            kg, m3 = _carga(ativos, p)
        pausa = int((inicio - chegada).total_seconds() / 60)
        espera += pausa
        detalhes.append(dict(Parada=chave[1], Km=t.km, Chegada=chegada.strftime("%d/%m %H:%M"),
                             Atendimento=inicio.strftime("%d/%m %H:%M"), Saída=fim.strftime("%d/%m %H:%M"),
                             Espera=pausa, Kg=kg, Volume=m3))
        instante = fim
    if ativos:
        raise ValueError("Há pedidos sem entrega no percurso.")
    litros = km / numero(p.rendimento, positivo=True)
    horas = Decimal(str((instante - p.partida).total_seconds())) / 3600
    valor = litros * numero(p.diesel, positivo=True) + km * numero(p.desgaste) + horas * numero(p.hora)
    return Percurso(tuple(s.chave for s in ordem), float(km), float(vazio), instante, float(litros),
                    centavos(valor + pedagio), tuple(detalhes), centavos(pedagio), espera)


def comparar(fixas, novo, trechos, p, a_bordo=(), travadas=0):
    """Comparação pelo mesmo ponto de partida, custos e compromisso de retorno."""
    base = simular(fixas, trechos, p, a_bordo)
    aceitas, recusas = [], []
    for ordem in opcoes(fixas, novo, travadas):
        try:
            aceitas.append(simular(ordem, trechos, p, a_bordo))
        except ValueError as exc:
            recusas.append((" → ".join(s.chave for s in ordem), str(exc)))
    aceitas.sort(key=lambda v: (v.custo, v.fim, v.vazio))
    return base, aceitas, recusas
