"""Roteiro de fretes salvos. Nenhum envio ou acesso à rede neste módulo."""
from dataclasses import dataclass
import re
from urllib.parse import quote, urlencode

from sqlalchemy.orm import joinedload

from database.models import Viagem, SaidaOperacional, CicloOperacional, FreteFinanceiro
from faeg_app import mapas
from faeg_app.core import situacao_operacional


@dataclass(frozen=True)
class Tarefa:
    chave: str
    tipo: str
    endereco: str
    feita: bool = False
    local: int | None = None
    codigo: str = ""
    avisos: tuple = ()


@dataclass(frozen=True)
class Grupo:
    titulo: str
    tarefas: tuple
    trechos: tuple
    divergente: bool


@dataclass(frozen=True)
class Parte:
    inicio: int
    fim: int
    url: str


def _endereco(local):
    campos = ("endereco_completo", "cidade", "uf", "cep")
    dados = {k: getattr(local, k) for k in campos} if local else {}
    if not str(dados.get("endereco_completo") or "").strip() or not dados.get("cidade") or not dados.get("uf"):
        return ""
    # Alguns cadastros antigos já trazem a UF no final do nome da cidade.
    uf = str(dados["uf"]).strip()
    cidade = str(dados["cidade"]).strip()
    if re.fullmatch(r"[A-Za-z]{2}", uf):
        dados["cidade"] = re.sub(rf"[\s,/-]+{uf}$", "", cidade, flags=re.I) or cidade
    return mapas.endereco(dados)


def carregar(db, ident, ciclo=False):
    """Só a seleção salva. Mesmo cliente ou nome de operação não cria vínculo."""
    atual = db.get(Viagem, ident)
    if not atual or situacao_operacional(atual.status_viagem) == "Cancelada":
        raise ValueError("Selecione um frete salvo que não esteja cancelado.")
    filtro = Viagem.id_ciclo == atual.id_ciclo if ciclo else Viagem.id_viagem == ident
    viagens = (db.query(Viagem).filter(filtro).options(
        joinedload(Viagem.financeiro_frete).joinedload(FreteFinanceiro.cliente),
        joinedload(Viagem.ciclo).joinedload(CicloOperacional.cliente),
        joinedload(Viagem.motorista), joinedload(Viagem.veiculo),
        joinedload(Viagem.local_coleta), joinedload(Viagem.local_entrega),
        joinedload(Viagem.saida_coleta).selectinload(SaidaOperacional.trechos))
        .order_by(Viagem.id_viagem).all())
    grupos = {}
    for v in viagens:
        estado = situacao_operacional(v.status_viagem)
        if estado == "Cancelada":
            continue
        s = v.saida_coleta
        if v.id_saida_coleta and (not s or s.id_ciclo != v.id_ciclo):
            raise ValueError("Revise a saída e o ciclo do frete antes de preparar o roteiro.")
        dia = (s.data_inicio if s else None) or v.data_coleta or v.data_operacao
        # Sem saída e sem data não se deve presumir que dois fretes saem juntos.
        lote = ("s", s.id_saida) if s else ("d", dia or v.id_viagem)
        chave = (lote, v.id_motorista, v.id_veiculo)
        if chave not in grupos:
            titulo = f"Saída {s.id_saida}" if s else "Sem saída vinculada"
            if dia:
                titulo += f" · {dia:%d/%m/%Y}"
            if not v.motorista or not v.veiculo:
                raise ValueError("Revise os vínculos da frota antes de montar o roteiro.")
            titulo += f" · {v.motorista.nome_completo} · {v.veiculo.placa}"
            conflito = bool(s and (s.id_veiculo != v.id_veiculo or
                                    s.id_motorista not in (None, v.id_motorista)))
            referencias = tuple((t.origem, t.destino) for t in s.trechos) if s and ciclo else ()
            grupos[chave] = [titulo, [], referencias, conflito]
        feita = bool(v.hora_real_entrega or estado in ("Entregue", "Concluída"))
        coletada = bool(feita or v.hora_real_coleta or estado == "Em Transporte")
        codigo = v.codigo_viagem or f"V{v.id_viagem}"
        cliente = v.financeiro_frete.cliente if v.financeiro_frete else getattr(v.ciclo, "cliente", None)
        frota = (("Motorista", v.motorista), ("Veículo", v.veiculo), ("Cliente", cliente))

        def notas(local):
            return tuple((nome, obj.observacao_interna.strip())
                         for nome, obj in (*frota, (local.nome_local if local else "Local", local))
                         if obj and (obj.observacao_interna or "").strip())

        grupos[chave][1].extend((
            Tarefa(f"c:{v.id_viagem}", "Coleta", _endereco(v.local_coleta),
                   coletada, v.id_local_coleta, codigo, notas(v.local_coleta)),
            Tarefa(f"e:{v.id_viagem}", "Entrega", _endereco(v.local_entrega),
                   feita, v.id_local_entrega, codigo, notas(v.local_entrega))))
    return tuple(Grupo(nome, tuple(t), refs, alerta) for nome, t, refs, alerta in grupos.values())


def agrupar(tarefas):
    """Uma parada para tarefas adjacentes no mesmo lugar. Preserva a volta."""
    pontos = []
    ultimo = None
    for t in tarefas:
        endereco = t.endereco.strip()
        acao = t.tipo + (" (realizada)" if t.feita else "")
        if pontos and endereco and pontos[-1][1].casefold() == endereco.casefold():
            if ultimo and t.local and ultimo != t.local:
                raise ValueError("Locais distintos com o mesmo endereço. Diferencie os acessos no ajuste.")
            anterior, rua = pontos[-1]
            pontos[-1] = (anterior + " + " + acao, rua)
        else:
            pontos.append((acao, endereco))
        ultimo = t.local
    return pontos


def _url(pontos):
    params = dict(api=1, travelmode="driving")
    if len(pontos) > 1:
        params["origin"] = pontos[0]
    params["destination"] = pontos[-1]
    if len(pontos) > 2:
        params["waypoints"] = "|".join(pontos[1:-1])
    return "https://www.google.com/maps/dir/?" + urlencode(params, quote_via=quote)


def preparar(pontos, teste=False):
    """Uma mensagem, com o mesmo ponto na divisa de dois links para celular."""
    if not pontos:
        raise ValueError("Nenhuma parada para incluir no roteiro.")
    enderecos = [texto for _, texto in pontos]
    for i, texto in enumerate(enderecos, 1):
        mapas.revisar_endereco(texto, i)
        if re.search(r"[|\\\x00-\x1f\x7f]|(?:www\.|[a-z]+://)", texto, re.I):
            raise ValueError(f"Revise o endereço do ponto {i}. Remova links ou separadores.")
    partes = []
    a = 0
    while True:
        b = min(len(enderecos), a + 5)
        while b > a:
            url = _url(enderecos[a:b])
            if len(url) <= 2048:
                break
            b -= 1
        if b == a or (b == a + 1 and len(enderecos) > 1):
            raise ValueError(f"Encurte o endereço do ponto {a + 1} ou do seguinte.")
        partes.append(Parte(a + 1, b, url))
        if b == len(enderecos):
            break
        a = b - 1
    texto = ["FAEG · Roteiro do motorista" if not teste else "TESTE · Roteiro de demonstração · Não executar", ""]
    texto.extend(f"{i}. {acao} — {rua}" for i, (acao, rua) in enumerate(pontos, 1))
    texto.append("")
    for numero, parte in enumerate(partes, 1):
        rotulo = "Google Maps" if len(partes) == 1 else (
            f"Parte {numero}/{len(partes)} · pontos {parte.inicio} a {parte.fim}")
        texto.extend([rotulo, parte.url, ""])
    texto.append("Confira a sequência, as entradas e as restrições do veículo antes de sair.")
    return partes, "\n".join(texto)


def whatsapp(texto):
    """Sem destinatário. Se for longo, o operador ainda pode copiar o roteiro inteiro."""
    url = "https://wa.me/?text=" + quote(texto, safe="")
    return url if len(url) <= 2048 else None
