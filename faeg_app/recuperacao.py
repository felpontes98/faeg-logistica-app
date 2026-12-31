"""Cópias de trabalho por conta. Nenhum comando financeiro é armazenado ou repetido."""
import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from database.models import CicloOperacional, CopiaPreenchimento, RascunhoViagem, Viagem
from database.rascunhos import abrir_rascunho, empacotar_rascunho
from faeg_app.gravacao import Conflito, PENDENTE, confirmar, escrita, versao, versao_frete

VALIDADE = timedelta(days=7)
CONFLITO = "Esta cópia foi retomada, descartada ou alterada em outra sessão. Confira o painel antes de continuar."
DESATUALIZADA = "O frete, o ciclo ou o rascunho mudou. Confira os dados atuais. A cópia não foi aplicada."


def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _resumo(valor):
    texto = json.dumps(valor, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(texto.encode()).hexdigest()


def _titular(estado):
    conta = estado.get("_conta_faeg")
    if not conta:
        raise Conflito("Entre novamente para acessar suas cópias.")
    return _resumo(["faeg", conta])


def _ativas(db, estado):
    return db.query(CopiaPreenchimento).filter(
        CopiaPreenchimento.titular == _titular(estado),
        CopiaPreenchimento.atualizado_em > agora() - VALIDADE)


def _obter(db, estado, codigo, revisao):
    item = _ativas(db, estado).filter_by(codigo=codigo).with_for_update().one_or_none()
    if item is None or item.revisao != revisao:
        raise Conflito(CONFLITO)
    return item


def consumir(db, estado):
    """Remover só a revisão editada e na mesma transação que salvou a ficha."""
    ref = estado.get("_copia")
    if ref:
        if (ref["viagem"], ref["rascunho"]) != _alvo(estado):
            raise Conflito(CONFLITO)
        db.delete(_obter(db, estado, ref["codigo"], ref["revisao"]))


def _alvo(estado):
    return estado.get("viagem_ativa_id") or 0, estado.get("rascunho_ativo_id") or None


def _bases(estado):
    return {k: _resumo(estado.get(k)) for k in ("_base_frete", "_base_ciclo", "_base_rascunho")}


def _referencia(item, dados):
    form = json.loads(dados["ficha"])["form"]
    previa = " · ".join(str(form[k]) for k in ("id_frete", "tipo_material", "rota_origem", "rota_destino")
                        if form.get(k))
    return dict(codigo=item.codigo, revisao=item.revisao, atualizado=item.atualizado_em, previa=previa,
                viagem=dados["viagem"], rascunho=dados["rascunho"], etapa=dados["etapa"],
                resumo=_resumo(dados["ficha"]), alterados=dados["alterados"])


def _alterados(estado):
    from faeg_app.core import _conteudo_ficha
    form, despesas, saidas = _conteudo_ficha(estado)
    base, gastos, trechos = estado["_ficha_guardada"]
    nomes = {k for k in form.keys() | base.keys() if form.get(k) != base.get(k)}
    if gastos != despesas:
        nomes.add("despesas")
    if trechos != saidas:
        nomes.add("saidas")
    if estado.get("_recuperada"):
        nomes.update(estado["_recuperada"])
    return sorted(nomes)


def disponivel(estado):
    """Na implantação com virada, manter o inventário da origem sem cópias pessoais."""
    return estado.get("_periodo_faeg", "producao") == "producao"


def guardar(abrir, estado, etapa):
    """Um registro por ficha em edição, sem escrita quando o conteúdo se repete."""
    if (not disponivel(estado) or not estado.get("_conta_faeg") or not estado.get("_auto_ativo", True)
            or estado.get(PENDENTE) or estado.get("_conflito_frete")
            or "_ficha_guardada" not in estado
            or estado.get("loaded_viagem_id") != estado.get("viagem_ativa_id")):
        return
    ref = estado.get("_copia")
    alvo = _alvo(estado)
    if ref and alvo != (ref["viagem"], ref["rascunho"]):
        raise Conflito(CONFLITO)
    alterados = _alterados(estado)
    if not alterados:
        if ref:
            descartar(abrir, estado, ref["codigo"], ref["revisao"])
        return
    from faeg_app.rascunhos_ui import ficha_para_rascunho
    ficha = empacotar_rascunho(ficha_para_rascunho(estado), estado.get("saidas_provisorias", []),
                                estado.get("despesas_temp", []))
    if ref and _resumo(ficha) == ref["resumo"]:
        return
    ciclo = estado.get("_base_ciclo")
    dados = dict(formato=1, viagem=alvo[0], rascunho=alvo[1], ciclo=ciclo[0] if ciclo else None,
                 etapa=etapa, bases=_bases(estado), ficha=ficha, alterados=alterados,
                 km_editado=bool(estado.get("km_componentes_editados")))
    titular = _titular(estado)
    with escrita(abrir, estado) as db:
        if ref:
            item = _obter(db, estado, ref["codigo"], ref["revisao"])
            item.revisao += 1
        else:
            item = CopiaPreenchimento(codigo=uuid4().hex, titular=titular, revisao=1)
            db.add(item)
        item.atualizado_em = agora()
        item.conteudo = json.dumps(dados, ensure_ascii=False)
        db.query(CopiaPreenchimento).filter(
            CopiaPreenchimento.titular == titular,
            CopiaPreenchimento.atualizado_em <= item.atualizado_em - VALIDADE,
        ).delete(synchronize_session=False)
        confirmar(db, estado, _copia=_referencia(item, dados))


def _ler(item):
    """Uma cópia incompatível não deve impedir a recuperação das demais."""
    try:
        dados = json.loads(item.conteudo)
        if (dados["formato"] != 1 or type(dados["etapa"]) is not int
                or dados["etapa"] not in range(1, 9)
                or type(dados["viagem"]) is not int or dados["viagem"] < 0
                or any(dados[k] is not None and type(dados[k]) is not int for k in ("ciclo", "rascunho"))
                or not isinstance(dados["bases"], dict) or not isinstance(dados["km_editado"], bool)
                or not isinstance(dados["alterados"], list)
                or not all(isinstance(k, str) for k in dados["alterados"])):
            raise ValueError
        form, saidas, despesas = abrir_rascunho(dados["ficha"])
        if (not form or not isinstance(saidas, list) or not isinstance(despesas, list)
                or not isinstance(json.loads(dados["ficha"])["form"], dict)):
            raise ValueError
        return dados, form, saidas, despesas
    except (KeyError, TypeError, AttributeError, ValueError, OverflowError):
        raise Conflito("Cópia ilegível ou incompatível. A ficha atual foi mantida.") from None


def listar(abrir, estado):
    if not disponivel(estado):
        return []
    resultado = []
    with abrir() as db:
        registros = _ativas(db, estado).order_by(CopiaPreenchimento.atualizado_em.desc())
        for item in registros:
            if item.codigo == (estado.get("_copia") or {}).get("codigo"):
                continue
            try:
                dados, *_ = _ler(item)
                resultado.append(_referencia(item, dados))
            except Conflito:
                resultado.append(dict(codigo=item.codigo, revisao=item.revisao,
                                      atualizado=item.atualizado_em, incompativel=True))
    return resultado


def descartar(abrir, estado, codigo, revisao):
    if not disponivel(estado):
        raise Conflito("Aguarde a liberação da produção para gerenciar suas cópias.")
    with escrita(abrir, estado) as db:
        db.delete(_obter(db, estado, codigo, revisao))
        atual = (estado.get("_copia") or {}).get("codigo")
        confirmar(db, estado, **({"_copia": None} if atual == codigo else {}))


def _conferir_origem(db, dados):
    viagem, ciclo, rascunho = dados["viagem"], dados["ciclo"], dados["rascunho"]
    bases = {}
    for chave, modelo, codigo in (("_base_frete", Viagem, viagem),
                                   ("_base_ciclo", CicloOperacional, ciclo),
                                   ("_base_rascunho", RascunhoViagem, rascunho)):
        if codigo:
            registro = db.get(modelo, codigo, with_for_update=True)
            if registro is None:
                raise Conflito(DESATUALIZADA)
            bases[chave] = versao_frete(registro) if modelo is Viagem else versao(registro)
    if dados["bases"] != _bases(bases):
        raise Conflito(DESATUALIZADA)
    return bases


def retomar(abrir, estado, codigo, revisao):
    """Revalidar a origem antes de transferir a edição. Não executar eventos antigos."""
    if not disponivel(estado):
        raise Conflito("Aguarde a liberação da produção para gerenciar suas cópias.")
    from faeg_app.core import ha_edicao
    if estado.get("_copia") or ("_ficha_guardada" in estado and ha_edicao(estado)):
        raise Conflito("Guarde ou conclua a ficha atual antes de retomar outra.")
    with escrita(abrir, estado) as db:
        item = _obter(db, estado, codigo, revisao)
        dados, form, saidas, despesas = _ler(item)
        bases = _conferir_origem(db, dados)
        item.revisao += 1
        resultado = dict(bases, form_data=form, saidas_provisorias=saidas, despesas_temp=despesas,
                         viagem_ativa_id=dados["viagem"], loaded_viagem_id=dados["viagem"],
                         rascunho_ativo_id=dados["rascunho"], km_componentes_editados=dados["km_editado"],
                         _copia=_referencia(item, dados), _recuperada=dados["alterados"])
        confirmar(db, estado)
    return resultado
