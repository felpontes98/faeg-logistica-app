"""Distribuição de um pagamento pelos fretes salvos do mesmo contratante."""
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from faeg_app.horario import hoje_local
from decimal import Decimal

from sqlalchemy.orm import selectinload

from database.models import Cliente, CicloOperacional, RecebimentoConjunto, RecebimentoFrete, Viagem
from faeg_app.gravacao import Conflito, versao_frete
from faeg_app.recebimentos import (
    assinatura, centavos, moeda, parcelas_pix, referencia_normalizada, registrar,
)

FORMAS = ("Pix", "Transferência", "TED", "Depósito", "Boleto", "Dinheiro", "Outros")


@dataclass(frozen=True)
class Frete:
    id: int
    cliente: int
    codigo: str
    destino: str
    contratado: int
    saldo: int
    ficha: tuple
    pagamentos: tuple


def em_aberto(db, ids=None):
    consulta = db.query(Viagem).options(
        selectinload(Viagem.financeiro_frete), selectinload(Viagem.recebimentos),
        selectinload(Viagem.ciclo).selectinload(CicloOperacional.financeiro),
        selectinload(Viagem.ciclo).selectinload(CicloOperacional.viagens),
    ).order_by(Viagem.id_viagem)
    if ids is not None:
        consulta = consulta.filter(Viagem.id_viagem.in_(ids))
    itens = {}
    for v in consulta:
        if v.status_viagem == "Cancelada":
            continue
        fin = v.financeiro_frete
        if fin is None and len(v.ciclo.viagens) == 1:
            fin = v.ciclo.financeiro
        if not fin:
            continue
        cliente = v.financeiro_frete.id_cliente if v.financeiro_frete else v.ciclo.id_cliente
        ativos = [x for x in v.recebimentos if not x.cancelado]
        total = centavos(fin.valor_negociado_total)
        saldo = total - sum(centavos(x.valor_recebido) for x in ativos)
        if cliente and saldo > 0:
            itens[v.id_viagem] = Frete(
                v.id_viagem, cliente, v.codigo_viagem or v.id_frete_externo or f"#{v.id_viagem}",
                v.rota_destino or "Destino não informado", total, saldo, versao_frete(v), assinatura(ativos))
    return itens


def opcoes(db):
    grupos = defaultdict(dict)
    for i, item in em_aberto(db).items():
        grupos[item.cliente][i] = item
    nomes = {i: nome for i, nome in db.query(Cliente.id_cliente, Cliente.razao_social)
             .filter(Cliente.id_cliente.in_(list(grupos))).order_by(Cliente.razao_social, Cliente.id_cliente)}
    return nomes, grupos


def distribuir(itens, total):
    """Sugerir até o saldo de cada frete, na ordem escolhida e sem arredondar frações."""
    restante = total
    sugestoes = {}
    for f in itens:
        sugestoes[f.id] = min(f.saldo, max(restante, 0))
        restante -= sugestoes[f.id]
    return sugestoes


def conferir_valores(cliente, itens, valores, total):
    if not itens or len({f.id for f in itens}) != len(itens) or set(valores) != {f.id for f in itens}:
        raise Conflito("Selecione cada frete uma única vez.")
    if not isinstance(total, int) or not 0 < total <= 999999999999:
        raise Conflito("Informe o total recebido.")
    for f in itens:
        if f.cliente != cliente:
            raise Conflito("Todos os fretes precisam ter o mesmo contratante.")
        valor = valores[f.id]
        if not isinstance(valor, int) or not 0 < valor <= f.saldo:
            raise Conflito(f"{f.codigo} precisa de um valor positivo até {moeda(f.saldo)}. "
                           "Ajuste a distribuição ou retire o frete.")
    if sum(valores.values()) != total:
        raise Conflito("A soma destinada aos fretes deve ser igual ao total recebido.")


def registrar_conjunto(db, cliente, itens, valores, total, data, forma, referencia, anexo=None, obs=""):
    """Usar dentro de escrita(). O chamador confirma tudo em uma única transação."""
    conferir_valores(cliente, itens, valores, total)
    ref = referencia.strip()
    chave = referencia_normalizada(ref)
    if not chave or len(ref) > 120 or forma not in FORMAS or not isinstance(data, date):
        raise Conflito("Informe a data, a forma e uma referência única do pagamento.")
    if len(obs) > 200:
        raise Conflito("Reduza a observação para até 200 caracteres.")
    atuais = em_aberto(db, list(valores))
    if any(atuais.get(f.id) != f for f in itens):
        raise Conflito("Um frete ou saldo mudou. Nada foi gravado. Reabra a lista e confira os valores.")
    ativos = db.query(RecebimentoFrete).filter_by(cancelado=False).all()
    if any(referencia_normalizada(r.referencia) == chave for r in ativos):
        raise Conflito("Esta referência já foi usada. Confira o histórico antes de registrar.")
    if anexo and db.query(RecebimentoConjunto.id_conjunto).join(RecebimentoFrete).filter(
        RecebimentoConjunto.resumo_arquivo == anexo.resumo,
        RecebimentoFrete.cancelado.is_(False),
    ).first():
        raise Conflito("Este mesmo arquivo já está ligado a um recebimento ativo.")
    grupo = RecebimentoConjunto(
        id_cliente=cliente, data_recebimento=data, forma_pagamento=forma, referencia=ref,
        valor_total=Decimal(total) / 100, arquivo=anexo.dados if anexo else None,
        tipo_arquivo=anexo.tipo if anexo else None, resumo_arquivo=anexo.resumo if anexo else None)
    db.add(grupo)
    db.flush()
    parcelas = []
    for item in itens:
        parte = valores[item.id]
        dados = dict(id_conjunto=grupo.id_conjunto, data_recebimento=data, forma_pagamento=forma,
                     referencia=ref, tipo_parcela="Saldo" if parte == item.saldo else "Pagamento Parcial",
                     valor_recebido=Decimal(parte) / 100, observacao=obs.strip() or None)
        recibo = registrar(
            db, item.id, item.pagamentos, Decimal(item.contratado) / 100, dados,
            contratante=cliente, ficha_aberta=item.ficha,
            total_pix=Decimal(total) / 100 if forma == "Pix" else None,
            aceite_pix=parcelas_pix(parcelas, ref) if forma == "Pix" else None)
        parcelas.append(db.get(RecebimentoFrete, recibo))
    return grupo.id_conjunto


def cancelar_conjunto(db, grupo, viagem, revisao, motivo):
    """Um estorno reabre os saldos juntos e mantém o comprovante no histórico."""
    itens = db.query(RecebimentoFrete).filter_by(id_conjunto=grupo, cancelado=False).with_for_update().all()
    if not grupo or not any(r.id_viagem == viagem for r in itens) or assinatura(itens) != revisao:
        raise Conflito("O recebimento conjunto mudou. Confira o histórico.")
    if not 6 <= len(motivo.strip()) <= 200:
        raise Conflito("Registre o motivo do cancelamento com 6 a 200 caracteres.")
    for r in itens:
        r.cancelado = True
        r.data_cancelamento = hoje_local()
        r.motivo_cancelamento = motivo.strip()
