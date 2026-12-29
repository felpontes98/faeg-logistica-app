"""Identificadores únicos por cadastro. A comparação não reescreve os dados."""
import re
from contextlib import contextmanager
from threading import RLock
from unicodedata import normalize
from faeg_app.gravacao import Conflito, bloquear

# A trava local complementa a trava transacional compartilhada no PostgreSQL.
_TRAVAS = {tipo: RLock() for tipo in ("Motorista", "Veiculo", "Cliente", "Fornecedor")}
REGRAS = {
    "Motorista": ("id_motorista", "nome_completo", ("cpf", "cnh_numero")),
    "Veiculo": ("id_veiculo", "descricao_marca", ("placa", "renavam")),
    "Cliente": ("id_cliente", "razao_social", ("cnpj_cpf",)),
    "Fornecedor": ("id_fornecedor", "nome_fantasia", ("cnpj",)),
}
ROTULOS = {"cpf": "CPF", "cnh_numero": "CNH", "placa": "Placa", "renavam": "RENAVAM",
           "cnpj_cpf": "CNPJ / CPF", "cnpj": "CNPJ"}


class RevisarCadastro(ValueError):
    def __init__(self, aviso, ficha=None):
        super().__init__(aviso)
        self.ficha = ficha


def comparar_como(valor):
    texto = normalize("NFKC", "" if valor is None else str(valor))
    return "".join(c for c in texto if c.isalnum()).upper()


PADROES = {
    "cpf": r"[0-9]{11}", "cnh_numero": r"[0-9]{11}", "renavam": r"[0-9]{11}",
    "cnpj": r"[A-Z0-9]{12}[0-9]{2}", "cnpj_cpf": r"(?:[0-9]{11}|[A-Z0-9]{12}[0-9]{2})",
    "placa": r"[A-Z]{3}[0-9][A-Z0-9][0-9]{2}",
}
EXEMPLOS = {"placa": "ABC-1234 ou ABC1D23", "cnpj": "14 posições, duas últimas numéricas",
            "cnpj_cpf": "CPF com 11 dígitos ou CNPJ com 14 posições"}


def formato_valido(campo, entrada):
    valor = normalize("NFKC", (entrada or "").strip())
    separadores = r"[\s-]" if campo == "placa" else r"[.\s/-]"
    limpo = re.sub(separadores, "", valor)
    return limpo.isascii() and bool(re.fullmatch(PADROES[campo], limpo.upper()))


def conferir(tipo, edicao, entradas, registros):
    id_campo, nome, campos = REGRAS[tipo]
    chaves = {}
    for campo in campos:
        valor = (entradas[campo] or "").strip()
        chave = comparar_como(valor)
        if not chave and (valor or campo not in ("renavam", "cnpj")):
            raise RevisarCadastro(f"{ROTULOS[campo]} precisa conter letras ou números.")
        if chave:
            chaves[campo] = chave

    originais = {}
    localizado = edicao is None
    for item in registros:
        def obter(campo):
            return item.get(campo) if isinstance(item, dict) else getattr(item, campo, None)

        codigo = obter(id_campo)
        if edicao is not None and codigo == edicao:
            originais = {k: obter(k) for k in campos}
            localizado = True
            continue
        for campo, chave in chaves.items():
            if chave == comparar_como(obter(campo)):
                raise RevisarCadastro(
                    f"{ROTULOS[campo]} já consta no cadastro nº {codigo}. "
                    "Confira o registro antes de continuar. Os campos digitados foram mantidos.",
                    (codigo, obter(nome)))
    if not localizado:
        raise RevisarCadastro("O cadastro em edição não está disponível. Reabra a ficha antes de salvar.")

    for campo, chave in chaves.items():
        if edicao is not None and entradas[campo] == originais.get(campo):
            continue
        if not formato_valido(campo, entradas[campo]):
            padrao = EXEMPLOS.get(campo, "11 dígitos")
            raise RevisarCadastro(f"{ROTULOS[campo]} em formato inválido. Use {padrao}.")


@contextmanager
def cadastro_conferido(abrir, modelo, lista, edicao, **entradas):
    tipo = modelo.__name__
    # Bloqueia duplicatas visíveis antes de solicitar uma sessão.
    conferir(tipo, edicao, entradas, lista)
    id_campo, nome, campos = REGRAS[tipo]
    with _TRAVAS[tipo], abrir() as sessao:
        bloquear(sessao)
        # A lista da interface pode ter até cinco minutos de defasagem.
        colunas = [getattr(modelo, c) for c in (id_campo, nome, *campos)]
        conferir(tipo, edicao, entradas, sessao.query(*colunas).all())
        yield sessao


def ficha_atual(db, modelo, codigo, original):
    ficha = db.get(modelo, codigo, with_for_update=True)
    if ficha is None or not original or any(
            getattr(ficha, campo) != valor for campo, valor in original.items()):
        raise Conflito("O cadastro mudou ou foi removido. Confira a lista e reabra a ficha. "
                       "Nenhum dado foi substituído.")
    return ficha


def conferir_fornecedor_sem_cnpj(db, codigo, nome, razao, categoria, cidade, uf):
    from database.models import Fornecedor

    def chave(*partes):
        return tuple(" ".join((p or "").split()).casefold() for p in partes)

    proposta = chave(nome, razao, categoria, cidade, uf)
    for atual in db.query(Fornecedor).all():
        if atual.id_fornecedor == codigo:
            continue
        if proposta == chave(atual.nome_fantasia, atual.razao_social, atual.categoria_servico,
                             atual.cidade, atual.uf):
            raise RevisarCadastro(
                f"Já existe um fornecedor com estes dados (nº {atual.id_fornecedor}). "
                "Confira a ficha. Se for outro, informe o CNPJ ou diferencie a unidade.",
                (atual.id_fornecedor, atual.nome_fantasia))


def conferir_local(db, codigo, nome, cliente, tipo, cep, endereco, cidade, uf):
    # Endereço sozinho não identifica a unidade. Filiais distintas podem compartilhá-lo.
    from database.models import Local
    def chave(n, t, c, e, m, u):
        return (" ".join((n or "").split()).casefold(), (t or "").strip().casefold(),
                comparar_como(c), " ".join((e or "").split()).casefold(),
                (m or "").strip().casefold(), (u or "").strip().casefold())
    proposta = chave(nome, tipo, cep, endereco, cidade, uf)
    for local in db.query(Local).filter_by(id_cliente=cliente).all():
        if local.id_local != codigo and proposta == chave(
                local.nome_local, local.tipo_instalacao, local.cep, local.endereco_completo,
                local.cidade, local.uf):
            raise Conflito(f"Já existe um local com estes dados (nº {local.id_local}). "
                           "Se for outra unidade, diferencie o nome.")
