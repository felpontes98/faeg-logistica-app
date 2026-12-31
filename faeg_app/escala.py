"""Revisão operacional por deslocamento físico e por parada pendente."""
from collections import defaultdict
from datetime import datetime, timedelta


def conferir(viagens, saidas, agora):
    hoje = agora.date()
    abertas, conflitos, sem_data, janelas = [], [], [], []
    por_saida, ciclos = {}, {}
    for v in viagens:
        if v.get("status") == "Cancelada":
            continue
        ciclos.setdefault(v.get("id_ciclo"), v)
        if v.get("id_saida_coleta"):
            por_saida.setdefault(v["id_saida_coleta"], v)
        if v.get("status") not in ("Planejada", "Em Transporte") or v.get("entregue"):
            continue
        for tipo, etapa in (("coleta", 5), ("entrega", 6)):
            if tipo == "coleta" and (v.get("coletado") or v["status"] == "Em Transporte"):
                continue
            dia = v.get("data_" + tipo)
            if not dia:
                sem_data.append((v["id_viagem"], etapa, f"{v['codigo_viagem']} · {tipo} sem data"))
        dia = v.get("data_entrega")
        ini, fim, hora = (v.get(k) for k in ("janela_inicio", "janela_fim", "hora_prevista_entrega"))
        if not (ini or fim):
            continue
        motivo = None
        if not ini or not fim or ini >= fim:
            motivo = "janela incompleta ou inválida"
        elif hora and not ini <= hora <= fim:
            motivo = "horário planejado fora da janela"
        elif dia:
            falta = datetime.combine(dia, fim) - agora.replace(tzinfo=None)
            if falta < timedelta():
                motivo = "janela encerrada"
            elif falta <= timedelta(hours=1):
                motivo = f"janela termina às {fim:%H:%M}"
        if motivo:
            janelas.append((v["id_viagem"], 6, f"{v['codigo_viagem']} · {motivo}"))

    recursos = defaultdict(list)
    vistos = set()
    for s in sorted(saidas, key=lambda linha: linha["data_inicio"] or hoje):
        sid, cid = s["id_saida"], s["id_ciclo"]
        if sid in vistos:
            continue
        vistos.add(sid)
        v = por_saida.get(sid) or ciclos.get(cid) or {}
        inicio, fim = s["data_inicio"], s["data_fim"]
        titulo = f"Saída #{sid} · {s['descricao']}"
        alvo = v.get("id_viagem")
        if not inicio or (inicio <= hoje and (not fim or fim > hoje or s["odometro_final"] is None
                                              or s["odometro_inicial"] is None)):
            situacao = "sem início" if not inicio else f"desde {inicio:%d/%m/%Y}"
            abertas.append((alvo, 2, f"{titulo} · {situacao}"))
        if not inicio:
            continue
        limite = fim or max(inicio, hoje)
        if limite < hoje and s["odometro_final"] is not None:
            continue
        for nome, chave in (("veículo", "id_veiculo"), ("motorista", "id_motorista")):
            if s[chave]:
                recursos[nome, s[chave]].append((sid, inicio, limite, alvo))
    pares = {}
    for (nome, codigo), linhas in recursos.items():
        for pos, (sid, inicio, fim, alvo) in enumerate(linhas):
            for outro, dia, _, segundo in linhas[pos + 1:]:
                if dia > fim:
                    break
                par = pares.setdefault((sid, outro), (alvo or segundo, dia, []))
                par[2].append(f"{nome} #{codigo}")
    for (sid, outro), (alvo, dia, nomes) in pares.items():
        conflitos.append((alvo, 2, f"{dia:%d/%m} · saídas #{sid} e #{outro} · " + " e ".join(nomes)))
    return {"Saídas abertas": abertas, "Escalas a conferir": conflitos,
            "Paradas sem data": sem_data, "Janelas em risco": janelas}
