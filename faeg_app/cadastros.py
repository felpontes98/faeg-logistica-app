"""Identificadores únicos por cadastro. A comparação não reescreve os dados."""
from contextlib import contextmanager
from threading import RLock
from unicodedata import normalize

# A trava reduz a janela entre conferência e commit em um mesmo processo.
# A unicidade entre processos requer garantia equivalente no banco.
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

    localizado = edicao is None
    for item in registros:
        def obter(campo):
            return item.get(campo) if isinstance(item, dict) else getattr(item, campo, None)

        codigo = obter(id_campo)
        if edicao is not None and codigo == edicao:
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


@contextmanager
def cadastro_conferido(abrir, modelo, lista, edicao, **entradas):
    tipo = modelo.__name__
    # Bloqueia duplicatas visíveis antes de solicitar uma sessão.
    conferir(tipo, edicao, entradas, lista)
    id_campo, nome, campos = REGRAS[tipo]
    with _TRAVAS[tipo], abrir() as sessao:
        # A lista da interface pode ter até cinco minutos de defasagem.
        colunas = [getattr(modelo, c) for c in (id_campo, nome, *campos)]
        conferir(tipo, edicao, entradas, sessao.query(*colunas).all())
        yield sessao
