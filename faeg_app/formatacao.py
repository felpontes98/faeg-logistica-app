"""Apresentação pt-BR. Nenhuma máscara comprova validade ou completa dígitos."""
import re

import pandas as pd

from faeg_app.cep import formatar as formatar_cep


def cep(valor):
    return formatar_cep(valor or "")


def numero(valor, casas=2):
    return f"{valor:,.{casas}f}".translate(str.maketrans(".,", ",."))


def tabela(linhas):
    """Só a exibição é local. A fonte numérica continua disponível para ordenar e calcular."""
    dados = pd.DataFrame(linhas)
    casas = {"Litros": 2, "KM entre Diesel": 0, "KM/L (indicativo)": 2,
             "R$/KM (indicativo)": 2, "Odômetro (km)": 0, "KM planejado": 2,
             "Odômetro inicial": 0, "Odômetro final": 0, "KM real": 0}
    formatos = {}
    for nome in dados.columns:
        if nome.endswith("(R$)") or nome in casas:
            def exibir(valor, n=casas.get(nome, 2)):
                return valor if isinstance(valor, str) else numero(valor, n)
            formatos[nome] = exibir
    if not formatos or dados.size > pd.get_option("styler.render.max_elements"):
        return dados
    return dados.style.format(formatos, na_rep="—")


def telefone(valor):
    texto = valor or ""
    local = re.sub(r"[\s().-]", "", texto)
    pais = local.startswith("+55") or re.fullmatch(r"55[0-9]{10,11}", local)
    if pais:
        local = local.removeprefix("+")[2:]
    if not re.fullmatch(r"[1-9][0-9](?:9[0-9]{8}|[2-5][0-9]{7})", local):
        return texto
    return ("+55 " if pais else "") + f"({local[:2]}) {local[2:-4]}-{local[-4:]}"


def documento(valor, tipo="ambos"):
    texto = valor or ""
    chave = re.sub(r"[.\s/-]", "", texto)
    if tipo != "cnpj" and re.fullmatch(r"[0-9]{11}", chave):
        return f"{chave[:3]}.{chave[3:6]}.{chave[6:9]}-{chave[9:]}"
    if tipo != "cpf" and re.fullmatch(r"[A-Za-z0-9]{12}[0-9]{2}", chave):
        chave = chave.upper()
        return f"{chave[:2]}.{chave[2:5]}.{chave[5:8]}/{chave[8:12]}-{chave[12:]}"
    return texto


def placa(valor):
    texto = valor or ""
    chave = re.sub(r"[\s-]", "", texto)
    if re.fullmatch(r"[A-Za-z]{3}[0-9]{4}", chave):
        return chave[:3].upper() + "-" + chave[3:]
    if re.fullmatch(r"[A-Za-z]{3}[0-9][A-Za-z][0-9]{2}", chave):
        return chave.upper()
    return texto


def para_gravar(entrada, anterior, formatador, *args):
    """Salvar outra alteração na ficha não deve reescrever um identificador legado."""
    novo = formatador(entrada.strip(), *args)
    if novo == formatador(anterior, *args):
        return anterior
    return novo
