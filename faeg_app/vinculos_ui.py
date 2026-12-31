"""Coordena os eventos da interface com os vínculos da ficha em edição."""
import streamlit as st

from faeg_app import vinculos as regras
from faeg_app import coleta
from faeg_app.rotas_ui import aplicar_decisao, capturar_edicoes


def focar_etapa(numero):
    """Só mover o foco ao navegar, sem acionar um botão ou roubar a digitação."""
    anterior = st.session_state.get("_ultima_etapa")
    st.session_state["_ultima_etapa"] = numero
    if anterior is None or anterior == numero:
        return
    # Somente o índice da página entra no script, sem dados do operador.
    st.html("""
        <script>
        (() => {
          let tentativas = 0;
          const focar = () => {
            const painel = document.querySelector('.st-key-etapa_frete_%d');
            if (painel && matchMedia("(max-width: 740px) and (pointer: coarse)").matches) {
              const titulo = painel.querySelector(".tab-title");
              if (titulo) {
                titulo.tabIndex = -1;
                titulo.focus({preventScroll: true});
                document.querySelector('[data-testid=stMain]')?.scrollTo({top: 0});
                return;
              }
            }
            const primeiroVisivel = seletor => painel && [...painel.querySelectorAll(seletor)]
              .find(el => el.getClientRects().length && getComputedStyle(el).visibility === 'visible'
                && !el.closest('[inert],[aria-hidden="true"],[aria-disabled="true"]'));
            // Relatórios abre sem campos editáveis. Focar a aba sem ativar exportações.
            const campo = primeiroVisivel(
              'input:not(:disabled):not([type=hidden]):not([type=file]),textarea:not(:disabled)'
            ) || primeiroVisivel('[role=tab][aria-selected=true]:not(:disabled)');
            if (campo) {
              campo.focus({preventScroll: true});
              campo.scrollIntoView({block: 'center'});
            } else if (++tentativas < 16) {
              requestAnimationFrame(focar);
            }
          };
          requestAnimationFrame(focar);
        })();
        </script>
    """ % int(numero), unsafe_allow_javascript=True)


def alterar_cliente():
    form = st.session_state["form_data"]
    if form.get("cli_id"):
        form["_cli_anterior"] = form["cli_id"]
    regras.trocar_cliente(form, st.session_state["w_cli_id"])
    st.session_state.pop("w_col_id", None)
    st.session_state.pop("w_opcao_coleta", None)


def solicitar_coleta(contexto, registro, unica):
    # O callback ainda enxerga a lista anterior. Decidir somente no novo render.
    st.session_state["_pedido_coleta"] = (contexto, registro, unica)


def selecionar_local(chave, contexto, locais):
    ident = st.session_state[chave]
    if not ident:
        form = st.session_state["form_data"]
        if contexto == form.get("_contexto_coleta"):
            regras.retirar_coleta(form, revisar=False)
        return
    local = next((l for l in locais if l["id_local"] == ident), None)
    if local:
        solicitar_coleta(contexto, regras.versao(local), False)


def buscar_outro(contexto, aba):
    form = st.session_state["form_data"]
    if contexto == form.get("_contexto_coleta"):
        regras.retirar_coleta(form, revisar=False)
        st.session_state["menu_operacional_radio"] = aba


def preparar_vinculos(ctx):
    """Antes do cabeçalho e do botão Salvar, inclusive na retomada de um rascunho."""
    estado = st.session_state
    form = estado["form_data"]
    capturar_edicoes(estado)
    dados = regras.catalogo(ctx)
    regras.revalidar(form, dados)
    evento = estado.pop("_pedido_coleta", None)
    if evento:
        contexto, registro, unica = evento
        if not regras.escolher(form, ctx.locais_db, contexto, registro, unica=unica):
            st.warning("A seleção de coleta mudou. Confira os dados e escolha novamente.")
        estado.pop("w_opcao_coleta", None)
    aplicar_decisao(estado)
    decisao = estado.pop("_pedido_execucao", None)
    if decisao and not coleta.escolher(form, *decisao):
        st.warning("Os dados da coleta mudaram. Confira quem executará a coleta na etapa 5.")
    for chave in regras.CAMPOS:
        widget = f"w_{chave}"
        if widget in estado and estado[widget] != form.get(chave, 0):
            del estado[widget]
    for campo, anterior in form.get("_revisar", {}).items():
        if campo in regras.CAMPOS:
            st.warning(f"{regras.CAMPOS[campo]} · referência anterior #{anterior}. "
                       "Confira e selecione novamente antes de concluir.")


def _solicitar_execucao(chave, revisao):
    opcao = st.session_state[chave]
    st.session_state["_pedido_execucao"] = (revisao, None if opcao == "" else opcao)


def painel_execucao(ctx):
    form = st.session_state["form_data"]
    motorista = next((m for m in ctx.motoristas_db if m["id_motorista"] == form.get("mot_id")), None)
    if motorista:
        st.text("Vínculo do motorista · " + (coleta.vinculo(motorista) or "Não informado"))
    tipo = form.get("execucao_coleta")
    versao = coleta.revisao(form)
    chave = f"w_execucao_coleta_{versao}"
    # Uma opção explícita para "A definir". None no widget pode omitir o evento de limpeza.
    opcoes = ["", coleta.PROPRIA, coleta.TERCEIROS]
    if not coleta.valido(tipo):
        st.warning("A classificação anterior não é reconhecida. Escolha uma opção para corrigir.")
    st.selectbox("Execução da coleta neste frete", opcoes,
                 index=opcoes.index(tipo or "") if coleta.valido(tipo) else None,
                 format_func=lambda valor: coleta.rotulo(valor or None), key=chave,
                 on_change=_solicitar_execucao, args=(chave, versao))
    st.caption("Você escolhe a execução por frete. Trocar motorista ou endereço mantém essa escolha.")


def painel_coleta(ctx, rotulo):
    form = st.session_state["form_data"]
    if not form.get("cli_id"):
        return
    st.subheader("Local de coleta")
    if form.get("col_id"):
        local = next(l for l in ctx.locais_db if l["id_local"] == form["col_id"])
        st.success("Coleta confirmada. Para trocar, use a etapa 5.")
        st.text(rotulo(local))
        return
    contexto = form["_contexto_coleta"]
    opcoes = regras.vinculados(form, ctx.locais_db)
    sugestao = form.get("_modelo_coleta")
    if sugestao:
        local = next((l for l in ctx.locais_db if regras.versao(l) == sugestao), None)
        if local:
            st.text(rotulo(local))
            st.caption("Sugestão do modelo. Para outro endereço, selecione a coleta na etapa 5.")
            st.button("Confirmar coleta do modelo", key="modelo_confirmar_" + contexto,
                      on_click=solicitar_coleta, args=(contexto, sugestao, False))
            return
        form.pop("_modelo_coleta", None)
        st.warning("O endereço do modelo mudou. Escolha a coleta novamente.")
    candidata = regras.proposta(form, ctx.locais_db)
    if candidata:
        st.info("Confira o local sugerido. A coleta só entra no frete após a confirmação.")
        st.text(rotulo(opcoes[0]))
        st.button("Confirmar coleta", key=f"confirmar_coleta_{contexto}_{candidata[2]}",
                  on_click=solicitar_coleta, args=(contexto, candidata[2], True))
    elif len(opcoes) > 1 and not form.get("_buscar_coleta"):
        rotulos = {l["id_local"]: rotulo(l) for l in opcoes}
        rotulos[0] = "Selecione um local..."
        st.selectbox("Escolha o local de coleta", [0] + [l["id_local"] for l in opcoes],
                     format_func=rotulos.get,
                     key="w_opcao_coleta", on_change=selecionar_local,
                     args=("w_opcao_coleta", contexto, opcoes))
    else:
        st.info("Escolha a coleta na etapa 5. Também é possível usar uma base independente ou de outro cliente.")
    st.button("Escolher outro local" if opcoes else "Buscar local de coleta",
              key=f"buscar_coleta_{contexto}", on_click=buscar_outro,
              args=(contexto, ctx.menu_itens[4]))
