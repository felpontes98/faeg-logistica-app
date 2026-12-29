"""Componente de CEP para Clientes e Locais. Só altera os campos desta edição."""
import streamlit as st

from faeg_app.cep import CAMPOS, Endereco, digitos, formatar

ROTULOS = dict(endereco_completo="Endereço Completo", cidade="Cidade", uf="UF")


def _decidir(chave, campo, cep, anterior, sugestao, usar):
    ss = st.session_state
    modelo = ss.get(chave)
    if not modelo:
        return
    ficha, chaves = modelo
    # Um clique antigo não pode decidir sobre outra consulta ou uma edição mais recente.
    if (ficha.cep != cep or formatar(ss[chaves["cep"]]) != cep
            or ss[chaves[campo]] != anterior or ficha.sugestoes.get(campo) != sugestao):
        return
    if usar:
        ss[chaves[campo]] = sugestao
        ficha.editar(campo, sugestao)
    else:
        ficha.sugestoes.pop(campo)


def campos_endereco(tipo, identificador, registro, provedor):
    ss = st.session_state
    if tipo == "cliente":
        nomes = [f"{identificador}_{k}" for k in ("cep", "endereco", "cidade", "uf")]
    else:
        nomes = [f"cad_loc_{k}_{identificador}" for k in ("cep", "end", "cid", "uf")]
    chaves = dict(zip(("cep", *CAMPOS), nomes))
    # A ficha nova pode continuar aberta quando se consulta ou cancela outra edição.
    # Guardar também as escolhas manuais vazias e a origem dos campos automáticos.
    edicao = "_endereco_" + tipo + "_edicao"
    chave = edicao if registro is not None else "_endereco_" + tipo + "_novo"
    if chave != edicao:
        ss.pop(edicao, None)
    kcep = chaves["cep"]
    inicial = chave not in ss or ss[chave][1] != chaves or kcep not in ss
    if inicial:
        ss[chave] = Endereco(registro), chaves
    ficha, _ = ss[chave]
    if not inicial:
        for campo in CAMPOS:
            atual = ss.get(chaves[campo], ficha.valores[campo])
            if atual != ficha.valores[campo]:
                ficha.editar(campo, atual)
        repetir = ss.pop(chave + "_repetir", None) == (kcep, ficha.cep)
        if provedor is None:
            ficha.iniciar(ss[kcep])
            ficha.pendente = None
        else:
            ficha.consultar(ss[kcep], provedor, ss.setdefault("_cache_cep", {}), repetir)
    # Sincronizar antes de construir os widgets para não disparar callbacks de edição.
    for campo, texto in {"cep": ficha.cep, **ficha.valores}.items():
        if ss.get(chaves[campo]) != texto:
            ss[chaves[campo]] = texto

    codigo, rua = st.columns([1.3, 4])
    codigo.text_input("CEP", key=kcep, placeholder="00000-000",
                      help=("Digite os oito números e saia do campo. Apenas o CEP é enviado ao ViaCEP." if provedor
                            else "Digite os oito números. Preencha o endereço manualmente."))
    rua.text_input(ROTULOS["endereco_completo"], key=chaves["endereco_completo"],
                   placeholder="Rua, número, complemento e bairro")
    cidade, uf = st.columns([4, 1.3])
    cidade.text_input("Cidade", key=chaves["cidade"])
    uf.text_input("UF", max_chars=2, key=chaves["uf"], placeholder="SP")

    if ficha.aviso:
        st.warning(ficha.aviso)
    if provedor is None:
        st.caption("Consulta de CEP não configurada. Informe endereço, cidade e UF.")
    elif digitos(ficha.cep) and (ficha.aviso or not ficha.consultado):
        st.button("Tentar novamente" if ficha.aviso else "Consultar CEP", key=kcep + "_buscar",
                  on_click=ss.__setitem__, args=(chave + "_repetir", (kcep, ficha.cep)))
    elif ficha.consultado and not ficha.aviso:
        automaticos = [ROTULOS[k] for k in CAMPOS if k not in ficha.manuais and ficha.valores[k]]
        if automaticos:
            st.caption("Preenchimento pelo CEP em " + ", ".join(automaticos)
                       + ". Confira e complete o número e o complemento antes de salvar.")
        if any(not v for v in ficha.valores.values()):
            st.caption("Confira os campos em branco. Você pode completá-los manualmente.")

    for campo, sugestao in ficha.sugestoes.items():
        st.text(f"Sugestão para {ROTULOS[campo]} · CEP {ficha.cep} · {sugestao}")
        if campo == "endereco_completo":
            st.caption("Manter o meu conserva todo o texto. Usar sugestão troca o endereço inteiro, "
                       "inclusive o número e o complemento.")
        args = (chave, campo, ficha.cep, ficha.valores[campo], sugestao)
        manter, usar = st.columns(2)
        manter.button("Manter o meu", key=chaves[campo] + "_manter",
                      on_click=_decidir, args=(*args, False))
        usar.button("Usar sugestão", key=chaves[campo] + "_usar",
                    on_click=_decidir, args=(*args, True))

    return (ficha.cep, *(ficha.valores[c] for c in CAMPOS))
