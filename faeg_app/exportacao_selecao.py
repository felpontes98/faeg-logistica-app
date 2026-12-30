"""Arquivos gerenciais montados exclusivamente com as linhas selecionadas."""
from datetime import date
from io import BytesIO
from textwrap import wrap

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from faeg_app.filtros import despesas_da_selecao, nome_cliente
from faeg_app.recebimentos import centavos, moeda
from faeg_app.reporting import _compilar_pdf_paginas, _pdf_esc


def _planilha(resumo, tabelas):
    livro = Workbook()
    livro.remove(livro.active)
    tabelas = {"Resumo": [{"Seleção": k, "Valor": v} for k, v in resumo.items()], **tabelas}
    for nome, linhas in tabelas.items():
        if not linhas:
            continue
        aba = livro.create_sheet(nome)
        campos = list(linhas[0])
        aba.append(campos)
        aba.freeze_panes = "B2"
        aba.sheet_view.showGridLines = False
        aba.sheet_properties.tabColor = "F34D25" if nome == "Resumo" else "234D6D"
        for c in aba[1]:
            c.fill = PatternFill("solid", fgColor="173D5C")
            c.font = Font(color="FFFFFF", bold=True)
            c.alignment = Alignment(vertical="center")
        aba.row_dimensions[1].height = 24
        for i, linha in enumerate(linhas, 2):
            for j, campo in enumerate(campos, 1):
                valor = linha[campo]
                celula = aba.cell(i, j, valor)
                if isinstance(valor, str):
                    celula.data_type = "s"  # inclusive textos começando por "="
                    celula.alignment = Alignment(wrap_text=True, vertical="center")
                elif isinstance(valor, date):
                    celula.number_format = "dd/mm/yyyy"
                elif campo.endswith("(R$)") or (nome == "Resumo" and j == 2 and linha["Seleção"].endswith("(R$)")):
                    celula.number_format = '"R$" #,##0.00'
                if i % 2 == 0:
                    celula.fill = PatternFill("solid", fgColor="EEF4F8")
        for j, campo in enumerate(campos, 1):
            largura = max(len(campo), max(len(str(linha[campo])) for linha in linhas))
            limite = 65 if nome == "Resumo" else 42
            aba.column_dimensions[get_column_letter(j)].width = max(18, min(limite, largura + 5))
        if nome != "Resumo":
            aba.auto_filter.ref = aba.dimensions
    buf = BytesIO()
    livro.save(buf)
    return buf.getvalue()


def excel_selecao(viagens, despesas, descricao):
    if not viagens:
        raise ValueError("Selecione ao menos um frete.")

    def total(campo):
        return sum(centavos(v[campo]) for v in viagens) / 100

    resumo = {
        "Filtros": descricao, "Fretes": len(viagens),
        "Receita considerada (R$)": total("receita_base"),
        "Recebido (R$)": total("total_recebido"),
        "Saldo em aberto (R$)": total("saldo_a_receber") if all(
            v["saldo_a_receber"] is not None for v in viagens) else "Conferir legado",
        "Despesas diretas (R$)": total("total_despesas"),
        "Resultado parcial (R$)": total("resultado_liquido"),
        "Critério": "Todos os pagamentos e gastos diretos ativos dos fretes selecionados. "
                    "Sem rateio dos custos comuns. Pagamentos de viagens canceladas ficam no caixa para conferência.",
    }
    fretes = [{
        "Viagem": v["codigo_viagem"], "ID Frete": v["id_frete"], "Cliente": nome_cliente(v),
        "Operação": v.get("data_operacao"), "Coleta": v.get("data_coleta"), "Entrega": v.get("data_entrega"),
        "Tipo": v["tipo_viagem"], "Situação": v["status"], "Financeiro": v["financeiro"],
        "Origem": v["rota_origem"], "Destino": v["rota_destino"],
        "Receita (R$)": v["receita_base"], "Recebido (R$)": v["total_recebido"],
        "Aberto (R$)": v["saldo_a_receber"], "Despesas (R$)": round(v["total_despesas"], 2),
        "Resultado parcial (R$)": round(v["resultado_liquido"], 2),
        "ID interno": v["id_viagem"],
    } for v in viagens]
    gastos = [{
        "Viagem": d["Código Viagem"], "Tipo": d["Tipo Despesa"], "Descrição": d["Descrição"],
        "Total (R$)": d["Valor Total (R$)"], "ID interno": d.get("_id_viagem"),
    } for d in despesas_da_selecao(viagens, despesas)]
    pagamentos = [{
        "Viagem": v["codigo_viagem"], "Data": r["data"], "Parcela": r["parcela"],
        "Recebido (R$)": float(r["valor"]), "ID interno": v["id_viagem"], "ID recebimento": r["id"],
    } for v in viagens for r in v["recebimentos_ativos"]]
    return _planilha(resumo, {"Fretes": fretes, "Despesas": gastos, "Recebimentos": pagamentos})


def excel_agenda(itens, descricao):
    if not itens:
        raise ValueError("Selecione ao menos uma pendência.")
    return _planilha({"Filtros": descricao, "Fretes": len({p.id_viagem for p in itens}),
                      "Saldo em aberto (R$)": sum(p.aberto for p in itens) / 100,
                      "Critério": "Somente o saldo das parcelas selecionadas. Conferir as parcelas sem vínculo na etapa 4."},
                     {"Agenda": [p.linha() for p in itens]})


def pdf_agenda(itens, descricao):
    if not itens:
        raise ValueError("Selecione ao menos uma pendência.")
    paginas = []

    def texto(x, y, valor, tamanho=9, negrito=False, cor="0.05 0.15 0.24"):
        fonte = "F2" if negrito else "F1"
        paginas[-1].append(f"BT /{fonte} {tamanho} Tf {cor} rg {x} {842-y} Td ({_pdf_esc(valor)}) Tj ET")

    total = moeda(sum(p.aberto for p in itens))

    def nova_pagina():
        paginas.append(["0.05 0.15 0.24 rg 0 790 595 52 re f", "0.95 0.30 0.15 rg 0 787 595 3 re f"])
        texto(32, 33, "FAEG   /   Agenda de recebimentos", 15, True, "1 1 1")
        y = 75
        for linha in wrap(" ".join(descricao.split()), 72):
            texto(32, y, linha, 8)
            y += 12
        texto(32, y + 9, f"Saldo da seleção   {total}", 11, True)
        y += 36
        for x, titulo in ((32, "Vencimento"), (126, "Situação"), (230, "Viagem / Frete"),
                          (350, "Parcela"), (475, "Aberto")):
            texto(x, y, titulo, 9, True)
        texto(32, 815, "Vencimentos da etapa 4. Confira parcelas sem vínculo antes de cobrar.", 8)
        return y + 19

    y = nova_pagina()
    for p in itens:
        cliente = wrap(" ".join(p.cliente.split()), 70) or ["-"]
        codigo = wrap(" ".join(f"{p.codigo} / {p.frete}".split()), 15)
        altura = 12 * (len(codigo) + len(cliente)) + 12
        if y + altura > 802:
            y = nova_pagina()
        texto(32, y, p.vencimento.strftime("%d/%m/%Y") if p.vencimento else "-", 8)
        texto(126, y, p.situacao, 8)
        texto(230, y, codigo[0], 8)
        texto(350, y, p.parcela, 8)
        texto(475, y, moeda(p.aberto), 8, True)
        y += 12
        for linha in codigo[1:]:
            texto(230, y, linha, 8)
            y += 12
        for linha in cliente:
            texto(32, y, linha, 8, False, "0.2 0.36 0.48")
            y += 12
        paginas[-1].append(f"0.82 0.88 0.92 RG 32 {846-y} m 563 {846-y} l S")
        y += 12
    return _compilar_pdf_paginas(paginas)
