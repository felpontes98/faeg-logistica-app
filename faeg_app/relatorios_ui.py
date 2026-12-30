"""Filtros e downloads compartilhados por Relatórios e Consultas."""
from datetime import datetime

import streamlit as st

from faeg_app import formatacao as fmt
from faeg_app.agenda_recebimentos import montar_agenda
from faeg_app.core import exibir_indicadores
from faeg_app.exportacao_selecao import excel_agenda, excel_selecao, pdf_agenda
from faeg_app.filtros import DATAS, Periodo, chave_cliente, intervalos, nome_cliente
from faeg_app.recebimentos import moeda
from faeg_app.virada import BRASILIA

MIME_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def hoje_local():
    return datetime.now(BRASILIA).date()


def escolher_periodo(prefixo, hoje, *, coluna_agenda=None):
    campo = "vencimento"
    if coluna_agenda is not None:
        area = coluna_agenda
    else:
        ref, area = st.columns(2)
        campo = ref.selectbox("Data de referência", [k for k in DATAS if k != "vencimento"],
                             format_func=DATAS.get, key=prefixo + "_campo")
    opcoes = intervalos(hoje)
    escolha = area.selectbox("Período de vencimento" if coluna_agenda is not None else "Período",
                             ["Todo o período", *opcoes, "Personalizado", "Sem data"],
                             key=prefixo + "_periodo")
    if escolha == "Personalizado":
        a, b = st.columns(2)
        inicio = a.date_input("De", key=prefixo + "_inicio", value=hoje.replace(day=1),
                              format="DD/MM/YYYY", min_value=None, max_value=None)
        fim = b.date_input("Até", key=prefixo + "_fim", value=hoje,
                           format="DD/MM/YYYY", min_value=None, max_value=None)
        if not inicio or not fim or inicio > fim:
            st.warning("Preencha as duas datas. A data final deve ser igual ou posterior à inicial.")
            return None
        return Periodo(campo, inicio, fim)
    return Periodo(campo, *opcoes.get(escolha, ()), sem_data=escolha == "Sem data")


def baixar_selecao(viagens, despesas, descricao, prefixo):
    st.download_button("Excel da seleção", data=excel_selecao(viagens, despesas, descricao),
                       file_name=f"FAEG_{prefixo}_{hoje_local():%Y%m%d}.xlsx", mime=MIME_XLSX,
                       key=f"dl_excel_{prefixo}", width="stretch", on_click="ignore")


def exibir_agenda(viagens, hoje):
    st.caption(f"Em aberto em {hoje:%d/%m/%Y} · Brasília. A agenda usa as previsões da etapa 4 "
               "e desconta pagamentos confirmados. Os filtros desta aba são independentes do painel.")
    nomes = {chave_cliente(v): nome_cliente(v) for v in viagens}
    a, b, c = st.columns([1.4, 1, 1.1])
    cliente = a.selectbox("Contratante", [None, *sorted(nomes, key=nomes.get)],
                          format_func=lambda k: nomes.get(k, "Todos"), key="agenda_cliente")
    situacao = b.selectbox("Situação da parcela",
                           ["Todas", "Vencido", "Vence hoje", "A vencer", "Sem data", "Conferir parcela"],
                           key="agenda_situacao")
    periodo = escolher_periodo("agenda", hoje, coluna_agenda=c)
    if periodo is None:
        return
    selecionadas = [v for v in viagens if cliente is None or chave_cliente(v) == cliente]
    agenda = montar_agenda(selecionadas, hoje)
    itens = [p for p in agenda if (situacao == "Todas" or p.situacao == situacao)
             and periodo.inclui({"vencimento": p.vencimento})]
    descricao = (f"Referência {hoje:%d/%m/%Y} | {periodo.descricao} | Situação: {situacao} | "
                 f"Cliente: {nomes.get(cliente, 'Todos')}")
    st.text(descricao)
    if any(v.get("financeiro_legado_ambiguo") or v.get("excedente_recebido") for v in selecionadas):
        st.info("Há valores antigos sem divisão por frete ou recebidos em excesso. "
                "Confira a situação financeira no Painel Geral. Esses casos ficam fora da cobrança.")
    sem_data = sum(p.vencimento is None and (situacao == "Todas" or situacao == p.situacao) for p in agenda)
    if periodo.inicio and sem_data:
        st.caption(f"{sem_data} pendência(s) sem vencimento definido fora do intervalo. "
                   "Use o período Sem data e a situação Todas para consultar.")
    if not itens:
        st.info("Nenhuma parcela em aberto para esta seleção.")
        return

    def soma(*estados):
        return moeda(sum(p.aberto for p in itens if not estados or p.situacao in estados))

    exibir_indicadores([("Total em aberto", soma(), "destaque"), ("Vencido", soma("Vencido")),
                        ("Vence hoje", soma("Vence hoje")), ("A vencer", soma("A vencer")),
                        ("Sem data ou a conferir", soma("Sem data", "Conferir parcela"))], colunas=5)
    if any(p.situacao == "Conferir parcela" for p in itens):
        st.warning("Conferir parcela · uma previsão diverge do contrato ou o pagamento pode corresponder "
                   "a mais de um vencimento. O saldo aparece uma vez, sem atribuir atraso. Confira a etapa 4.")
    st.caption(f"{len(itens)} pendência(s) em {len({p.id_viagem for p in itens})} frete(s). "
               "Quitados e cancelados ficam fora da agenda.")
    st.dataframe(fmt.tabela([p.linha() for p in itens]), hide_index=True, width="stretch",
                 column_config={"Vencimento": st.column_config.DateColumn(format="DD/MM/YYYY")})
    pdf, excel = st.columns(2)
    pdf.download_button("PDF da agenda", pdf_agenda(itens, descricao),
                        file_name=f"FAEG_Agenda_{hoje:%Y%m%d}.pdf", mime="application/pdf",
                        key="dl_agenda_pdf", width="stretch", on_click="ignore")
    excel.download_button("Excel da agenda", excel_agenda(itens, descricao),
                          file_name=f"FAEG_Agenda_{hoje:%Y%m%d}.xlsx", mime=MIME_XLSX,
                          key="dl_agenda_excel", width="stretch", on_click="ignore")
