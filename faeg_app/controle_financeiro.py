"""Validação do contrato na mesma transação de escrita da viagem."""
from faeg_app.gravacao import Conflito
from faeg_app.recebimentos import assinatura, centavos, moeda

EM_REVISAO = "Cancelada · conferir acerto"


def conferir_contrato(db, frete, form, estado, confirmacao):
    """Não transferir caixa nem ocultar um excedente em uma edição do contrato."""
    from database.models import RecebimentoFrete
    cancelando = form.get("status_viagem") == "Cancelada"
    motivo = (form.get("motivo_cancelamento") or "").strip()
    if cancelando and not 6 <= len(motivo) <= 200:
        raise Conflito("Informe o motivo do cancelamento na etapa 8 (6 a 200 caracteres).")
    if frete is None:
        return
    cancelada = frete.status_viagem == "Cancelada"
    if cancelada and not cancelando:
        raise Conflito("A viagem está cancelada. Confira o acerto antes de qualquer reabertura.")
    if cancelada and frete.motivo_cancelamento and motivo != frete.motivo_cancelamento:
        raise Conflito("Preserve o motivo registrado no cancelamento.")
    financeiro = frete.financeiro_frete
    if financeiro is None and len(frete.ciclo.viagens) == 1:
        financeiro = frete.ciclo.financeiro
    cliente = frete.financeiro_frete.id_cliente if frete.financeiro_frete else frete.ciclo.id_cliente
    anterior = centavos(financeiro.valor_negociado_total if financeiro else 0)
    novo = centavos(form.get("valor_negociado"))
    troca = cliente != form.get("cli_id")
    ativos = db.query(RecebimentoFrete).filter_by(
        id_viagem=frete.id_viagem, cancelado=False).with_for_update().all()
    pago = sum(centavos(r.valor_recebido) for r in ativos)
    if ativos and troca:
        raise Conflito(f"Há {moeda(pago)} em recebimentos ativos do contratante original. "
                       "A troca foi bloqueada. Confira a etapa 4. Sua edição foi mantida.")
    if cancelando and (troca or novo != anterior):
        raise Conflito("O cancelamento preserva o contratante e o valor original. Confira as etapas 3 e 4.")
    if novo != anterior and novo < pago:
        raise Conflito(f"Recebido {moeda(pago)}. O novo contrato de {moeda(novo)} deixaria "
                       f"{moeda(pago - novo)} de excedente. Confira os recebimentos na etapa 4.")
    if (cancelando and not cancelada) or (ativos and novo < anterior):
        proposta = (frete.id_viagem, cliente, anterior, novo, assinatura(ativos),
                    form.get("status_viagem"), motivo)
        if confirmacao != proposta:
            resumo = (f"Frete {frete.codigo_viagem or frete.id_viagem} · recebido {moeda(pago)}. ")
            resumo += ("Cancelamento para conferência. O histórico será preservado." if cancelando
                       else f"Redução de {moeda(anterior)} para {moeda(novo)}.")
            estado["_rever_contrato"] = (proposta, resumo)
            raise Conflito("Confira o impacto financeiro antes de confirmar. Os campos foram mantidos.")
