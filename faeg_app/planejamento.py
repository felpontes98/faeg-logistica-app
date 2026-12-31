"""Origem dos dados e limites da simulação manual. Apenas leitura."""
from datetime import datetime, time
from hashlib import sha256

from database.models import Local, ParametroConsumoVeiculo, SaidaOperacional, Veiculo, Viagem
from faeg_app import agenda
from faeg_app.simulador import Parada
from faeg_app.vinculos import CAMPOS_LOCAL, versao


def dados_frete(v):
    return dict(agenda.carregar(v), codigo=v.codigo_viagem or f"V{v.id_viagem}",
                col_id=v.id_local_coleta, ent_id=v.id_local_entrega, peso_kg=float(v.peso_bruto_kg or 0),
                volume_m3=float(v.volume_m3 or 0), status_viagem=v.status_viagem,
                execucao_coleta=v.execucao_coleta)


def ler(db, form, ident, locais):
    """Selecionar apenas a saída vinculada. Nunca somar os km dos fretes irmãos."""
    ref = form.get("saida_coleta_ref") or ""
    sid = int(ref[2:]) if ref.startswith("s:") and ref[2:].isdigit() else None
    s = db.get(SaidaOperacional, sid) if sid else None
    if sid and (not s or s.id_veiculo != form.get("vei_id")):
        raise ValueError("Confira o vínculo da saída e do veículo na etapa 2.")
    atual = db.get(Viagem, ident) if ident else None
    if ident and (not atual or atual.status_viagem == "Cancelada"):
        raise ValueError("Frete indisponível. Reabra a ficha.")
    if s and ident and s.id_ciclo != atual.id_ciclo:
        raise ValueError("A saída mudou de ciclo. Confira o vínculo antes de simular.")
    if s and not ident and (form.get("tipo_viagem") != "Ciclo" or
                            s.ciclo.nome_operacao.strip().casefold() != (form.get("ciclo_nome") or "").strip().casefold()):
        raise ValueError("Confira a saída do ciclo atual.")
    outros = []
    if s:
        from faeg_app.core import situacao_operacional
        for v in sorted(s.fretes_coletados, key=lambda x: x.id_viagem):
            if v.id_viagem != ident and not v.hora_real_entrega and situacao_operacional(v.status_viagem) not in ("Cancelada", "Concluída", "Entregue"):
                outros.append(dados_frete(v))
    veiculo = db.get(Veiculo, form["vei_id"])
    if not veiculo:
        raise ValueError("O veículo não está disponível. Revise a frota.")
    preco = db.get(ParametroConsumoVeiculo, form["vei_id"])
    ids = {v.get(k) for v in [form, *outros] for k in ("col_id", "ent_id")} - {None, 0}
    pontos = {l.id_local: {k: getattr(l, k) for k in CAMPOS_LOCAL}
              for l in db.query(Local).filter(Local.id_local.in_(ids))}
    tela = {l["id_local"]: versao(l) for l in locais}
    if set(pontos) != ids or any(tela.get(i) != versao(l) for i, l in pontos.items()):
        raise ValueError("Um endereço mudou. Atualize os cadastros e confira a ficha.")
    campos = ("vei_id", "mot_id", "cli_id", "tipo_viagem", "ciclo_nome", "data_op", "rota_origem",
              "rota_destino", "col_id", "ent_id", "peso_kg", "volume_m3", "qt_volumes", "execucao_coleta",
              "peso_base", "peso_informado_kg", "tipo_material", "tipo_frete", "saida_coleta_ref", *agenda.ATRIBUTOS)
    capacidade = (float(veiculo.capacidade_carga_kg or 0), float(veiculo.capacidade_volume_m3 or 0))
    consumo = (float(preco.km_por_litro), float(preco.preco_litro_referencia)) if preco else (0., 0.)
    meta = ((s.id_saida, s.id_motorista, s.data_inicio, s.km_planejado_manual,
             s.km_saida_coletas, s.km_rota_principal, s.km_retorno_base, bool(s.trechos)) if s else None)
    dados = (ident, tuple(form.get(k) for k in campos), outros, sorted((k, versao(x)) for k, x in pontos.items()),
             meta, capacidade, consumo)
    chave = sha256(repr(dados).encode()).hexdigest()
    real = None
    if s and s.odometro_inicial is not None and s.odometro_final is not None and s.odometro_final >= s.odometro_inicial:
        real = s.odometro_final - s.odometro_inicial
    return dict(revisao=chave, saida=sid, outros=outros, pontos=pontos, real=real,
                capacidade=capacidade, consumo=consumo, historico=bool(s and s.trechos),
                inicio=s.data_inicio if s else None)


def parada(dados, coleta, local, partida, minutos, kg, m3):
    """Data diferente do dia da saída requer espera. Hora planejada é referência mínima."""
    tipo = "coleta" if coleta else "entrega"
    dia = dados.get("data_" + tipo) or partida.date()
    planejada = dados.get("hora_plan_col" if coleta else "hora_plan_ent")
    ini = None if coleta else dados.get("janela_entrega_inicio")
    fim = None if coleta else dados.get("janela_entrega_fim")
    if (ini is None) != (fim is None) or (ini and fim <= ini):
        raise ValueError("Revise a janela de entrega. Informe início e fim no mesmo dia.")
    try:
        expediente = agenda.interpretar(local.get("restricao_horario"))
    except ValueError:
        raise ValueError(f"Confirme o horário de atendimento de {local.get('nome_local', tipo)}.") from None
    abertura = max(ini or time.min, planejada or time.min, expediente.abertura if expediente else time.min)
    fechamento = min(fim or time.max, expediente.fechamento if expediente else time.max)
    if abertura > fechamento:
        raise ValueError(f"{dados['codigo']} · {tipo} sem intervalo comum com o atendimento.")
    return Parada(dados["codigo"], coleta, kg, m3, minutos, datetime.combine(dia, abertura),
                  datetime.combine(dia, fechamento))
