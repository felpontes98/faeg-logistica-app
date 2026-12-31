"""Caixa por data efetiva. O cabeçalho de um conjunto nunca vira uma parcela."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from textwrap import wrap

from sqlalchemy import func
from database.models import (CicloOperacional, Cliente, FreteFinanceiro, RecebimentoConjunto,
                             RecebimentoFrete, Viagem)
from faeg_app.recebimentos import centavos, moeda, referencia_normalizada


def consultar(db):
    r, g = RecebimentoFrete, RecebimentoConjunto
    cliente = func.coalesce(FreteFinanceiro.id_cliente, CicloOperacional.id_cliente)
    # Sem anexos ou consultas por frete. Uma linha por lançamento, inclusive cancelados.
    return db.query(
        r.id_recebimento, r.data_recebimento, r.data_cancelamento, r.cancelado, r.valor_recebido,
        r.id_conjunto, r.forma_pagamento, r.referencia, r.id_viagem, r.total_comprovante_pix,
        g.valor_total, g.data_recebimento.label("dia_grupo"), g.id_cliente.label("cliente_grupo"),
        g.forma_pagamento.label("forma_grupo"), g.referencia.label("ref_grupo"),
        Viagem.codigo_viagem, Viagem.status_viagem, cliente.label("contratante"), Cliente.razao_social,
    ).select_from(r).join(Viagem, r.id_viagem == Viagem.id_viagem).join(
        CicloOperacional, Viagem.id_ciclo == CicloOperacional.id_ciclo
    ).outerjoin(FreteFinanceiro, Viagem.id_viagem == FreteFinanceiro.id_viagem).outerjoin(
        Cliente, Cliente.id_cliente == cliente
    ).outerjoin(g, g.id_conjunto == r.id_conjunto).order_by(r.id_recebimento).all()


def _chave(r):
    if r.id_conjunto:
        return ("Conjunto", r.id_conjunto)
    ref = referencia_normalizada(r.referencia)
    if r.forma_pagamento == "Pix" and ref and r.total_comprovante_pix:
        return ("Pix", r.contratante, r.data_recebimento, ref)
    return ("Recibo", r.id_recebimento)


def _conferencia(linhas):
    r = linhas[0]
    total = sum(centavos(x.valor_recebido) for x in linhas)
    if any(centavos(x.valor_recebido) <= 0 for x in linhas):
        return "Valor inválido"
    if any(x.cancelado and (not x.data_cancelamento or x.data_cancelamento < x.data_recebimento) for x in linhas):
        return "Conferir cancelamento"
    if r.id_conjunto:
        if (total != centavos(r.valor_total) or len({x.id_viagem for x in linhas}) != len(linhas)
                or len({(x.cancelado, x.data_cancelamento) for x in linhas}) != 1
                or any(x.dia_grupo != x.data_recebimento or x.cliente_grupo != x.contratante
                       or x.forma_pagamento != x.forma_grupo
                       or referencia_normalizada(x.ref_grupo) != referencia_normalizada(x.referencia)
                       for x in linhas)):
            return "Conferir conjunto"
    elif r.total_comprovante_pix:
        limites = {centavos(x.total_comprovante_pix) for x in linhas}
        ativo = sum(centavos(x.valor_recebido) for x in linhas if not x.cancelado)
        if len(limites) != 1 or ativo > centavos(r.total_comprovante_pix):
            return "Conferir Pix"
    return ""


@dataclass(frozen=True)
class Movimento:
    dia: date | None
    tipo: str
    origem: str
    cliente: str
    forma: str
    rateio: tuple
    valor: int
    alerta: str

    @property
    def composicao(self):
        return "  |  ".join(self.rateio)


def movimentos(registros, periodo, cliente=None):
    grupos = defaultdict(list)
    for r in registros:
        grupos[_chave(r)].append(r)
    resultado = []
    for chave, partes in grupos.items():
        conferir = _conferencia(partes)
        eventos = defaultdict(list)
        for r in partes:
            if cliente is not None and cliente != r.contratante:
                continue
            eventos[r.data_recebimento, "Entrada", r.contratante].append(r)
            if r.cancelado:
                eventos[r.data_cancelamento, "Cancelamento", r.contratante].append(r)
        for (dia, tipo, cid), itens in eventos.items():
            if not periodo.inclui({"movimento": dia}):
                continue
            r = itens[0]
            parcelas = []
            for x in itens:
                codigo = x.codigo_viagem or f"V{x.id_viagem}"
                nota = " · viagem cancelada" if x.status_viagem == "Cancelada" else ""
                if tipo == "Entrada" and x.cancelado:
                    nota += " · cancelado em " + (x.data_cancelamento.strftime("%d/%m/%Y")
                                                   if x.data_cancelamento else "data a conferir")
                parcelas.append(f"{codigo} (#{x.id_recebimento}) {moeda(centavos(x.valor_recebido))}{nota}")
            rotulo = f"{chave[0]} #{r.id_conjunto or partes[0].id_recebimento}"
            resultado.append(Movimento(
                dia, tipo, rotulo, f"#{cid} · {r.razao_social or 'A conferir'}",
                r.forma_pagamento or "Sem forma", tuple(parcelas),
                sum(centavos(x.valor_recebido) for x in itens), (conferir if dia else "Sem data"),
            ))
    return sorted(resultado, key=lambda x: (x.dia is None, x.dia, x.tipo != "Entrada", x.origem))


def totais(itens):
    entrada, cancelado = (sum(m.valor for m in itens if m.tipo == tipo and not m.alerta)
                          for tipo in ("Entrada", "Cancelamento"))
    return entrada, cancelado, entrada - cancelado


def linhas(itens, *, excel=False):
    return [{"Data": m.dia if excel else m.dia.strftime("%d/%m/%Y") if m.dia else "Sem data",
             "Movimento": m.tipo, "Registro": m.origem, "Contratante": m.cliente,
             "Forma": m.forma, "Valor (R$)": m.valor / 100 if excel else moeda(m.valor),
             "Composição": m.composicao, "Conferência": m.alerta or "Incluído"}
            for m in itens]


def excel(itens, descricao):
    from faeg_app.exportacao_selecao import _planilha
    entrada, cancelado, liquido = totais(itens)
    return _planilha({"Filtro": descricao, "Entradas (R$)": entrada / 100,
                      "Cancelamentos (R$)": cancelado / 100, "Líquido dos registros (R$)": liquido / 100,
                      "Fora dos totais": sum(bool(m.alerta) for m in itens)},
                     {"Caixa": linhas(itens, excel=True)})


def pdf(itens, descricao):
    from faeg_app.reporting import _compilar_pdf_paginas, _pdf_esc
    paginas = []
    entrada, cancelado, liquido = totais(itens)

    def escrever(y, texto, destaque=False):
        fonte = "F2" if destaque else "F1"
        paginas[-1].append(f"BT /{fonte} 9 Tf 0.07 0.19 0.3 rg 32 {842-y} Td ({_pdf_esc(texto)}) Tj ET")

    def pagina():
        paginas.append(["0.96 0.3 0.1 rg 32 808 531 3 re f"])
        escrever(54, f"FAEG   /   Caixa de recebimentos                                      {len(paginas)}", True)
        y = 72
        for linha in wrap(" ".join(descricao.split()), 75):
            escrever(y, linha)
            y += 12
        escrever(y + 6, f"Entradas {moeda(entrada)}     Cancelamentos {moeda(cancelado)}", True)
        escrever(y + 21, f"Líquido dos registros {moeda(liquido)}     Fora dos totais {sum(bool(m.alerta) for m in itens)}", True)
        escrever(815, "Cancelamento de registro não comprova devolução bancária. Valores a conferir ficam fora dos totais.")
        return y + 45

    y = pagina()
    for m in itens:
        dia = m.dia.strftime("%d/%m/%Y") if m.dia else "Sem data"
        for n, bloco in enumerate([f"{dia}   {m.tipo}   {m.origem}   {m.forma}   {moeda(m.valor)}   {m.alerta}",
                                   m.cliente, *m.rateio]):
            for linha in wrap(" ".join(bloco.split()), 76):
                if y > (744 if n == 0 else 785):
                    y = pagina()
                    if n:
                        escrever(y, m.origem + " · continuação", True)
                        y += 14
                escrever(y, linha, n == 0)
                y += 13
        y += 9
    return _compilar_pdf_paginas(paginas)
