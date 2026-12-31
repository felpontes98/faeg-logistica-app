"""Comprovante técnico por conta. A consulta nunca executa o comando original."""
from datetime import datetime, timezone
from hashlib import sha256
from re import fullmatch
from uuid import uuid4

from sqlalchemy import insert, select, text, update

from database.models import RegistroGravacao as Registro


OPERACOES = {
    "viagem": "Nova viagem", "editar_viagem": "Alteração de viagem",
    "rascunho": "Rascunho", "saida": "Saída da base", "consumo": "Parâmetros de consumo",
    "receber": "Recebimento", "cancelar_recebimento": "Cancelamento de recebimento",
    "conjunto": "Recebimento conjunto", "cancelar_conjunto": "Cancelamento de conjunto",
    "despesa": "Despesa", "cancelar_despesa": "Cancelamento de despesa",
    "atribuir": "Atribuição de despesa", "estornar": "Estorno de atribuição",
    "motorista": "Motorista", "veiculo": "Veículo", "cliente": "Cliente",
    "excluir_motorista": "Exclusão de cadastro · Motorista",
    "excluir_veiculo": "Exclusão de cadastro · Veículo",
    "excluir_cliente": "Exclusão de cadastro · Cliente",
    "excluir_local": "Exclusão de cadastro · Local",
    "excluir_fornecedor": "Exclusão de cadastro · Fornecedor",
    "local": "Local", "fornecedor": "Fornecedor",
}
SITUACOES = {"confirmada": "Confirmada", "desfeita": "Desfeita", "pendente": "Em conferência"}


def titular(estado):
    conta = estado.get("_conta_faeg")
    if not conta:
        raise ValueError("Conta não identificada.")
    return sha256(("faeg-gravacoes:" + conta).encode()).hexdigest()


def _destino(engine):
    url = engine.url
    return sha256(repr((url.host, url.port, url.database, url.username)).encode()).hexdigest()


def _filtro(dono, engine):
    return (Registro.titular == dono) & (Registro.destino == _destino(engine))


def _situacao(conn, item):
    # Um XID isolado nunca é prova de sucesso. A confirmação precisa fazer
    # parte da mesma transação que gravou o frete, cadastro ou pagamento.
    if item.situacao == "confirmada":
        return "confirmada"
    if item.situacao == "desfeita":
        return "desfeita"
    if item.xid and conn.dialect.name == "postgresql":
        status = conn.scalar(text("SELECT pg_xact_status(CAST(:xid AS xid8))"), {"xid": item.xid})
        if status == "aborted":
            return "desfeita"
    return "pendente"


def _consulta(dono, engine):
    return select(Registro.__table__).where(_filtro(dono, engine))


def consultar(engine, dono, codigo):
    with engine.connect() as conn:
        item = conn.execute(_consulta(dono, engine).where(Registro.codigo == codigo)).one_or_none()
        return _situacao(conn, item) if item else "pendente"


def por_protocolo(engine, estado, protocolo):
    """Consultar apenas a conta autenticada. Nunca escolher entre prefixos iguais."""
    chave = protocolo.strip().lower()
    if not fullmatch("[0-9a-f]{10}", chave):
        raise ValueError("Informe os dez caracteres do protocolo.")
    consulta = _consulta(titular(estado), engine).where(Registro.codigo.startswith(chave))
    with engine.connect() as conn:
        linhas = conn.execute(consulta.limit(2)).all()
        if len(linhas) != 1:
            raise ValueError("Sem resultado único para esta conta. Confira o histórico antes de repetir a operação.")
        return linhas[0], _situacao(conn, linhas[0])


def recentes(engine, estado):
    """Manter as pendências visíveis mesmo quando há várias gravações novas."""
    consulta = _consulta(titular(estado), engine)
    with engine.connect() as conn:
        ordem = (Registro.instante.desc(), Registro.codigo.desc())
        ultimos = consulta.with_only_columns(Registro.codigo).order_by(*ordem).limit(10)
        linhas = conn.execute(consulta.where(
            (Registro.situacao == "pendente") | Registro.codigo.in_(ultimos)).order_by(*ordem)).all()
        saida = []
        for posicao, item in enumerate(linhas):
            situacao = _situacao(conn, item)
            if situacao == "pendente" or posicao < 10:
                saida.append((item, situacao))
        return sorted(saida, key=lambda par: par[1] != "pendente")


def preparar(db, estado, pedido, operacao, referencia):
    """Executado com a trava de escrita. Falha na reserva impede o COMMIT."""
    from faeg_app.gravacao import Conflito

    engine = db.get_bind()
    dono = titular(estado)
    if estado.get("_periodo_faeg", "producao") not in ("producao", "homologacao"):
        raise Conflito("Gravação bloqueada. Confira a liberação manual.")
    escopo = _filtro(dono, engine)
    if operacao not in OPERACOES or (referencia is not None and type(referencia) is not int):
        raise Conflito("Confira a identificação da operação antes de salvar.")
    conn = db.connection()
    anteriores = conn.execute(_consulta(dono, engine).where(Registro.situacao == "pendente")).all()
    for item in anteriores:
        if _situacao(conn, item) != "desfeita":
            raise Conflito("Há uma gravação em conferência. Consulte Minhas gravações no painel antes de continuar.")
        db.execute(update(Registro).where(escopo, Registro.codigo == item.codigo,
                                         Registro.situacao == "pendente").values(situacao="desfeita"))

    codigo = uuid4().hex
    dados = dict(codigo=codigo, titular=dono, destino=_destino(engine), operacao=operacao,
                 referencia=referencia, instante=datetime.now(timezone.utc).replace(tzinfo=None),
                 xid=pedido["xid"])
    if conn.dialect.name == "postgresql":
        # A reserva sobrevive à perda da sessão. Não contém ficha, dados bancários,
        # arquivo ou instruções de reenvio. Só a transação principal pode confirmá-la.
        from faeg_app import virada
        with engine.begin() as reserva:
            if virada.gerenciado(engine.url) or "_periodo_faeg" in estado:
                virada.exigir_gravacao(reserva, estado)
            reserva.execute(insert(Registro).values(**dados, situacao="pendente"))
        alterado = db.execute(update(Registro).where(escopo, Registro.codigo == codigo,
                                                    Registro.situacao == "pendente")
                              .values(situacao="confirmada").returning(Registro.codigo)).scalar_one_or_none()
        if alterado != codigo:
            raise Conflito("Não foi possível vincular a confirmação à operação.")
    else:
        # SQLite é usado nos testes e admite apenas um escritor por vez.
        db.execute(insert(Registro).values(**dados, situacao="confirmada"))
    pedido.update(codigo=codigo, titular=dono)
