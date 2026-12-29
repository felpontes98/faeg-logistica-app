"""Peso bruto em kg. A entrada e o cálculo pendente não alteram o total aceito."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

TOTAL = "Total da carga"
UNITARIO = "Por volume"
BASES = (TOTAL, UNITARIO)
MAXIMO_KG = Decimal("9999999999.99")  # Numeric(12, 2) já existente
CENTESIMO = Decimal("0.01")


def numero(valor):
    if valor is None:
        return None
    try:
        n = Decimal(str(valor))
        return n if n.is_finite() else None
    except InvalidOperation:
        return None


def kg(n):
    texto = f"{n:,.3f}" if n != n.quantize(CENTESIMO) else f"{n:,.2f}"
    return texto.translate(str.maketrans(",.", ".,")) + " kg"


@dataclass(frozen=True)
class Conferencia:
    aviso: str = ""
    total: Decimal | None = None
    calculo: str = ""
    assinatura: tuple = ()

    @property
    def pendente(self):
        return bool(self.aviso)


def restaurar(form):
    """Na reabertura de um frete só se conhece o total, nunca o peso unitário."""
    atual = form.get("peso_kg") or 0
    form["peso_base"] = TOTAL if atual else None
    form["peso_informado_kg"] = atual or None
    form.pop("_peso_aceite", None)


def conferir(form):
    anterior = numero(form.get("peso_kg", 0) or 0)
    if anterior is None or not 0 <= anterior <= MAXIMO_KG:
        return Conferencia("Confira o peso bruto anterior.")
    if "peso_informado_kg" not in form and "peso_base" not in form:
        return Conferencia()
    base = form.get("peso_base")
    entrada = form.get("peso_informado_kg")
    if entrada is None and not base and not anterior:
        return Conferencia()
    valor = numero(entrada)
    if valor is None or not 0 <= valor <= MAXIMO_KG:
        return Conferencia("Informe um peso válido em kg ou descarte a proposta.")
    if base not in BASES:
        return Conferencia("Esse peso é o total da carga ou o peso de cada volume? Escolha a base do peso.")
    if valor != valor.quantize(Decimal("0.001")):
        return Conferencia("Use até três casas decimais no peso em kg.")
    quantidade = 1
    if base == UNITARIO:
        quantidade = form.get("qt_volumes")
        if type(quantidade) is not int or not 1 <= quantidade <= 2147483647:
            return Conferencia("Informe a quantidade de volumes para calcular o peso total.")
        if not valor:
            return Conferencia("Informe um peso por volume maior que zero.")
    bruto = valor * quantidade
    total = bruto.quantize(CENTESIMO, rounding=ROUND_HALF_UP)
    if total > MAXIMO_KG or (bruto and not total):
        return Conferencia("O total deve ficar entre 0,01 e 9.999.999.999,99 kg.")
    calculo = (f"{quantidade} × {kg(valor)} = {kg(total)}" if base == UNITARIO
               else f"Total da carga · {kg(total)}")
    if total != bruto:
        calculo += " (total arredondado para duas casas)"
    assinatura = (base, str(valor.normalize()), quantidade, str(total), str(anterior.normalize()))
    mesmo = (total == anterior and
             ((base == TOTAL and valor == anterior) or form.get("_peso_aceite") == list(assinatura[:4])))
    aviso = "" if mesmo else "Confira o cálculo e confirme o peso total antes de concluir."
    return Conferencia(aviso, total, calculo, assinatura)


def confirmar(form, assinatura):
    """Conferir novamente no clique para rejeitar uma prévia vencida."""
    atual = conferir(form)
    if atual.total is None or not atual.pendente or assinatura != atual.assinatura:
        return False
    form["peso_kg"] = float(atual.total)
    form["_peso_aceite"] = list(assinatura[:4])
    return True
