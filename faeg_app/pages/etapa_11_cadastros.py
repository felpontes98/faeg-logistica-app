"""Etapa 11 — Cadastros gerais e parâmetros de veículos do Sistema Web FAEG."""
from html import escape
from faeg_app.observacoes import aviso

import streamlit as st
from faeg_app import formatacao as fmt

from faeg_app.ambientes import sessao as SessionLocal
from database.models import Cliente, Fornecedor, Local, Motorista, Veiculo
from sqlalchemy.exc import IntegrityError
from faeg_app.cadastros import (
    cadastro_conferido, conferir_fornecedor_sem_cnpj, conferir_local, ficha_atual, RevisarCadastro,
)
from faeg_app.gravacao import confirmar, escrita, proteger
from faeg_app.cep import INVALIDO, digitos
from faeg_app.cep_ui import campos_endereco
from faeg_app.core import (
    CATEGORIAS_DESPESA_FORNECEDOR,
    carregar_listas_base,
    render_navegacao_rodape,
    to_float,
    to_int,
)


def _avisar_revisao(erro):
    carregar_listas_base.clear()
    st.warning(str(erro))
    if erro.ficha:
        codigo, nome = erro.ficha
        with st.expander("Conferir cadastro existente"):
            st.text(f"Cadastro nº {codigo} · {nome}")
            st.caption("Para editar a ficha existente, use a lista de cadastros abaixo. "
                       "Nenhum registro foi unido ou substituído.")


@proteger
def render(ctx, *, consultar_cep=None):
    MENU_ITENS = ctx.menu_itens
    clientes_db = ctx.clientes_db
    fornecedores_db = ctx.fornecedores_db
    locais_db = ctx.locais_db
    from faeg_app.modelos_frete import revisar_local
    motoristas_db = ctx.motoristas_db
    veiculos_db = ctx.veiculos_db

    st.markdown(
        """
            <div class="tab-header-wrap">
                <div class="tab-title"><i class="fa-solid fa-address-book"></i> Cadastros Gerais</div>
                <span class="tab-step-pill">Etapa 11 de 11</span>
            </div>
            """,
        unsafe_allow_html=True,
    )

    cli_map_cad = {c["id_cliente"]: c for c in clientes_db}

    tab_mot, tab_vei, tab_cli, tab_loc, tab_forn = st.tabs(
        [
            "Motoristas",
            "Veículos",
            "Clientes",
            "Locais / Bases",
            "Fornecedores / Postos",
        ]
    )

    # ----------------------------------------------------------------------
    # ABA 1: MOTORISTAS
    # ----------------------------------------------------------------------
    with tab_mot:
        with st.container(border=True):
            st.markdown('<div class="card-faeg-azul"></div>', unsafe_allow_html=True)
            st.markdown(
                "<div class='cadastro-titulo'>"
                "<i class='fa-solid fa-id-card'></i> Cadastro de Motoristas</div>",
                unsafe_allow_html=True,
            )

            edit_mot_id = st.session_state.get("edit_mot_id", None)
            mot_edit_obj = st.session_state.get("_original_mot") if edit_mot_id else None

            if mot_edit_obj:
                st.markdown(
                    f"<div class='edit-banner-pill'>Editando Motorista: {escape(str(mot_edit_obj['nome_completo']))}</div>",
                    unsafe_allow_html=True,
                )

            # Chaves mudam apenas após sucesso ou troca de registro editado.
            # Em erro de validação/duplicidade, todos os campos permanecem preenchidos.
            versao_mot = "versao_edicao_mot" if mot_edit_obj else "versao_cad_mot"
            prefixo_mot = f"cad_mot_{edit_mot_id or 'novo'}_{st.session_state.get(versao_mot, 0)}"
            with st.form("form_cad_mot", clear_on_submit=False, enter_to_submit=False):
                mc1, mc2, mc3 = st.columns([2.6, 1.3, 1.3])
                m_nome = mc1.text_input(
                    "Nome Completo *",
                    key=f"{prefixo_mot}_nome",
                    placeholder="Ex: Carlos Eduardo Mendes",
                    value=mot_edit_obj["nome_completo"] if mot_edit_obj else "",
                )
                m_cpf = mc2.text_input(
                    "CPF *",
                    key=f"{prefixo_mot}_cpf",
                    placeholder="000.000.000-00",
                    value=fmt.documento(mot_edit_obj.get("cpf"), "cpf") if mot_edit_obj else "",
                )
                m_tel = mc3.text_input(
                    "Telefone / WhatsApp",
                    key=f"{prefixo_mot}_telefone",
                    placeholder="(11) 99999-9999",
                    value=fmt.telefone(mot_edit_obj.get("telefone_contato")) if mot_edit_obj else "",
                )

                mc4, mc5, mc6, mc7 = st.columns([1.4, 0.9, 1.2, 1.7])
                m_cnh = mc4.text_input(
                    "Número CNH *",
                    key=f"{prefixo_mot}_cnh",
                    placeholder="00000000000",
                    value=mot_edit_obj["cnh_numero"] if mot_edit_obj else "",
                )
                cats_cnh = ["C", "D", "E", "AE", "B"]
                idx_cat_m = (
                    cats_cnh.index(mot_edit_obj["cnh_categoria"])
                    if mot_edit_obj and mot_edit_obj.get("cnh_categoria") in cats_cnh
                    else 2
                )
                m_cat = mc5.selectbox("Categoria", cats_cnh, index=idx_cat_m, key=f"{prefixo_mot}_categoria")
                m_val_cnh = mc6.date_input(
                    "Validade CNH",
                    key=f"{prefixo_mot}_validade_cnh",
                    value=mot_edit_obj.get("cnh_validade") if mot_edit_obj else None,
                    format="DD/MM/YYYY",
                )
                # Uma ficha antiga sem vínculo não pode virar CLT por omissão.
                vinculos_ops = ["", "Frota Própria (CLT)", "Agregado", "Terceiro (TAC)", "Outros"]
                vinculo_atual = (mot_edit_obj or {}).get("vinculo") or ""
                if vinculo_atual not in vinculos_ops:
                    vinculos_ops.append(vinculo_atual)
                m_vinc = mc7.selectbox(
                    "Vínculo", vinculos_ops, index=vinculos_ops.index(vinculo_atual),
                    format_func=lambda valor: valor or "Não informado", key=f"{prefixo_mot}_vinculo",
                ) or None

                m_obs = st.text_area(
                    "Observações internas", key=f"{prefixo_mot}_observacao", max_chars=1000,
                    value=(mot_edit_obj or {}).get("observacao_interna") or "",
                    help="O aviso aparece ao selecionar o cadastro. Não entra na mensagem do motorista.",
                ).strip() or None
                btn_txt_mot = "Atualizar Motorista" if mot_edit_obj else "Cadastrar Motorista"
                if st.form_submit_button(btn_txt_mot, width="stretch"):
                    if not m_nome.strip() or not m_cpf.strip() or not m_cnh.strip():
                        st.error("Preencha Nome Completo, CPF e Número da CNH.")
                    else:
                        try:
                            with cadastro_conferido(SessionLocal, Motorista, motoristas_db,
                                                    edit_mot_id, cpf=m_cpf, cnh_numero=m_cnh) as db:
                                if mot_edit_obj:
                                    obj_m = ficha_atual(db, Motorista, edit_mot_id, mot_edit_obj)
                                    if obj_m is None:
                                        raise RevisarCadastro("Registro indisponível. Confira a lista antes de editar.")
                                    obj_m.observacao_interna = m_obs
                                    obj_m.nome_completo = m_nome.strip()
                                    obj_m.cpf = fmt.para_gravar(m_cpf, obj_m.cpf, fmt.documento, "cpf")
                                    obj_m.telefone_contato = fmt.para_gravar(m_tel, obj_m.telefone_contato, fmt.telefone)
                                    obj_m.cnh_numero = m_cnh.strip()
                                    obj_m.cnh_categoria = m_cat
                                    obj_m.cnh_validade = m_val_cnh
                                    obj_m.vinculo = m_vinc
                                else:
                                    db.add(
                                        Motorista(
                                            observacao_interna=m_obs,
                                            nome_completo=m_nome.strip(),
                                            cpf=fmt.documento(m_cpf.strip(), "cpf"),
                                            telefone_contato=fmt.telefone(m_tel.strip()),
                                            cnh_numero=m_cnh.strip(),
                                            cnh_categoria=m_cat,
                                            cnh_validade=m_val_cnh,
                                            vinculo=m_vinc,
                                        )
                                    )
                                confirmar(db, st.session_state, operacao="motorista")
                            st.session_state["edit_mot_id"] = None
                            carregar_listas_base.clear()
                            st.session_state["versao_cad_mot"] = st.session_state.get("versao_cad_mot", 0) + 1
                            st.toast("Motorista salvo com sucesso!", icon="✅")
                            st.rerun()
                        except RevisarCadastro as erro:
                            _avisar_revisao(erro)
                        except IntegrityError:
                            st.error("CPF ou CNH já cadastrado para outro motorista.")

            if mot_edit_obj:
                if st.button("Cancelar Edição de Motorista", key="cancel_ed_mot", width="stretch"):
                    st.session_state["edit_mot_id"] = None
                    st.rerun()

            if motoristas_db:
                with st.expander(f"Gerenciar Motoristas ({len(motoristas_db)})", expanded=True):
                    for m in motoristas_db:
                        mid = m["id_motorista"]
                        lm1, lm2, lm3 = st.columns([5.8, 0.88, 0.88], vertical_alignment="center")
                        lm1.markdown(
                            f"**{escape(str(m['nome_completo']))}** <span style='color:var(--slate, #64748B);font-size:0.78rem;'>| CNH: {escape(str(m['cnh_numero']))} ({escape(str(m['cnh_categoria']))}) | {escape(str(m.get('vinculo') or '-'))}</span>",
                            unsafe_allow_html=True,
                        )
                        if lm2.button("Editar", key=f"ed_m_{mid}", width="stretch"):
                            st.session_state["confirm_ed_mot"] = mid
                            st.session_state["confirm_dl_mot"] = None
                            st.rerun()
                        if lm3.button("Excluir", key=f"dl_m_{mid}", width="stretch"):
                            st.session_state["_excluir_mot"] = dict(m)
                            st.session_state["confirm_dl_mot"] = mid
                            st.session_state["confirm_ed_mot"] = None
                            st.rerun()

                        if st.session_state.get("confirm_ed_mot") == mid:
                            st.markdown(
                                f"<div class='confirm-box-edit'>Confirmar edição de <strong>{escape(str(m['nome_completo']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar edição", key=f"ok_ed_m_{mid}", width="stretch"):
                                st.session_state["versao_edicao_mot"] = st.session_state.get("versao_edicao_mot", 0) + 1
                                st.session_state["_original_mot"] = dict(m)
                                st.session_state["edit_mot_id"] = mid
                                st.session_state["confirm_ed_mot"] = None
                                st.rerun()
                            if b_no.button("Cancelar", key=f"no_ed_m_{mid}", width="stretch"):
                                st.session_state["confirm_ed_mot"] = None
                                st.rerun()

                        if st.session_state.get("confirm_dl_mot") == mid:
                            st.markdown(
                                f"<div class='confirm-box-del'>Excluir permanentemente <strong>{escape(str(m['nome_completo']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar exclusão", key=f"ok_dl_m_{mid}", width="stretch"):
                                try:
                                    with escrita(SessionLocal, st.session_state) as db:
                                        obj = ficha_atual(db, Motorista, mid, st.session_state.get("_excluir_mot"))
                                        if obj:
                                            db.delete(obj)
                                            confirmar(db, st.session_state, operacao="excluir_motorista")
                                    st.session_state["confirm_dl_mot"] = None
                                    carregar_listas_base.clear()
                                    st.toast("Motorista excluído!", icon="🗑️")
                                    st.rerun()
                                except IntegrityError:
                                    st.error("Não é possível excluir: motorista já possui viagens vinculadas.")
                            if b_no.button("Cancelar", key=f"no_dl_m_{mid}", width="stretch"):
                                st.session_state["confirm_dl_mot"] = None
                                st.rerun()

    # ----------------------------------------------------------------------
    # ABA 2: VEÍCULOS
    # ----------------------------------------------------------------------
    with tab_vei:
        with st.container(border=True):
            st.markdown('<div class="card-faeg-laranja"></div>', unsafe_allow_html=True)
            st.markdown(
                "<div class='cadastro-titulo'>"
                "<i class='fa-solid fa-truck-front'></i> Cadastro de Veículos (Frota)</div>",
                unsafe_allow_html=True,
            )

            edit_vei_id = st.session_state.get("edit_vei_id", None)
            vei_edit_obj = st.session_state.get("_original_vei") if edit_vei_id else None

            if vei_edit_obj:
                st.markdown(
                    f"<div class='edit-banner-pill'>Editando Veículo: {escape(str(vei_edit_obj['descricao_marca']))} ({escape(fmt.placa(vei_edit_obj['placa']))})</div>",
                    unsafe_allow_html=True,
                )

            prefixo_vei = f"cad_vei_{edit_vei_id or 'novo'}_{st.session_state.get('versao_cad_vei', 0)}"
            with st.form("form_cad_vei", clear_on_submit=False, enter_to_submit=False):
                vc1, vc2, vc3 = st.columns([2.6, 1.2, 1.4])
                v_desc = vc1.text_input(
                    "Descrição / Marca / Modelo *",
                    key=f"{prefixo_vei}_descricao",
                    placeholder="Ex: Scania R450 Highline",
                    value=vei_edit_obj["descricao_marca"] if vei_edit_obj else "",
                )
                v_placa = vc2.text_input(
                    "Placa *",
                    key=f"{prefixo_vei}_placa",
                    placeholder="ABC1234 ou ABC1D23",
                    value=fmt.placa(vei_edit_obj.get("placa")) if vei_edit_obj else "",
                )
                tipos_v = ["Carreta", "Bitrem", "Rodotrem", "Truck", "Toco", "3/4", "VUC", "Utilitário", "Van", "HR"]
                if vei_edit_obj and vei_edit_obj.get("tipo_veiculo") and vei_edit_obj["tipo_veiculo"] not in tipos_v:
                    tipos_v.append(vei_edit_obj["tipo_veiculo"])
                idx_tv = (
                    tipos_v.index(vei_edit_obj["tipo_veiculo"])
                    if vei_edit_obj and vei_edit_obj.get("tipo_veiculo") in tipos_v
                    else 0
                )
                v_tipo = vc3.selectbox("Tipo de Veículo", tipos_v, index=idx_tv, key=f"{prefixo_vei}_tipo")

                vc4, vc5, vc6, vc7 = st.columns([1.6, 1.0, 1.3, 1.3])
                v_renavam = vc4.text_input(
                    "RENAVAM",
                    key=f"{prefixo_vei}_renavam",
                    placeholder="00000000000",
                    value=(vei_edit_obj.get("renavam") or "") if vei_edit_obj else "",
                )
                v_ano = vc5.number_input(
                    "Ano",
                    key=f"{prefixo_vei}_ano",
                    min_value=1980,
                    max_value=2035,
                    step=1,
                    value=to_int(vei_edit_obj.get("ano_fabricacao"), 2024) if vei_edit_obj else 2024,
                )
                v_cap_kg = vc6.number_input(
                    "Capacidade (KG)",
                    key=f"{prefixo_vei}_capacidade_kg",
                    min_value=0.0,
                    step=500.0,
                    format="%.2f",
                    value=to_float(vei_edit_obj.get("capacidade_carga_kg"), 0.0) if vei_edit_obj else 0.0,
                )
                v_cap_m3 = vc7.number_input(
                    "Volume (m³)",
                    key=f"{prefixo_vei}_capacidade_m3",
                    min_value=0.0,
                    step=5.0,
                    format="%.2f",
                    value=to_float(vei_edit_obj.get("capacidade_volume_m3"), 0.0) if vei_edit_obj else 0.0,
                )

                v_obs = st.text_area(
                    "Observações internas", key=f"{prefixo_vei}_observacao", max_chars=1000,
                    value=(vei_edit_obj or {}).get("observacao_interna") or "",
                    help="O aviso aparece ao selecionar o cadastro. Não entra na mensagem do motorista.",
                ).strip() or None
                btn_txt_vei = "Atualizar Veículo" if vei_edit_obj else "Cadastrar Veículo"
                if st.form_submit_button(btn_txt_vei, width="stretch"):
                    if not v_desc.strip() or not v_placa.strip():
                        st.error("Preencha Descrição/Modelo e Placa.")
                    else:
                        try:
                            with cadastro_conferido(SessionLocal, Veiculo, veiculos_db,
                                                    edit_vei_id, placa=v_placa, renavam=v_renavam) as db:
                                if vei_edit_obj:
                                    obj_v = ficha_atual(db, Veiculo, edit_vei_id, vei_edit_obj)
                                    if obj_v is None:
                                        raise RevisarCadastro("Registro indisponível. Confira a lista antes de editar.")
                                    obj_v.observacao_interna = v_obs
                                    obj_v.descricao_marca = v_desc.strip()
                                    obj_v.placa = fmt.para_gravar(v_placa, obj_v.placa, fmt.placa)
                                    obj_v.tipo_veiculo = v_tipo
                                    obj_v.renavam = v_renavam.strip() if v_renavam.strip() else None
                                    obj_v.ano_fabricacao = to_int(v_ano, 2024)
                                    obj_v.capacidade_carga_kg = to_float(v_cap_kg, 0.0)
                                    obj_v.capacidade_volume_m3 = to_float(v_cap_m3, 0.0)
                                else:
                                    db.add(
                                        Veiculo(
                                            observacao_interna=v_obs,
                                            descricao_marca=v_desc.strip(),
                                            placa=fmt.placa(v_placa.strip()),
                                            tipo_veiculo=v_tipo,
                                            renavam=v_renavam.strip() if v_renavam.strip() else None,
                                            ano_fabricacao=to_int(v_ano, 2024),
                                            capacidade_carga_kg=to_float(v_cap_kg, 0.0),
                                            capacidade_volume_m3=to_float(v_cap_m3, 0.0),
                                        )
                                    )
                                confirmar(db, st.session_state, operacao="veiculo")
                            st.session_state["edit_vei_id"] = None
                            carregar_listas_base.clear()
                            st.session_state["versao_cad_vei"] = st.session_state.get("versao_cad_vei", 0) + 1
                            st.toast("Veículo salvo com sucesso!", icon="✅")
                            st.rerun()
                        except RevisarCadastro as erro:
                            _avisar_revisao(erro)
                        except IntegrityError:
                            st.error("Placa ou RENAVAM já cadastrado para outro veículo.")

            if vei_edit_obj:
                if st.button("Cancelar Edição de Veículo", key="cancel_ed_vei", width="stretch"):
                    st.session_state["edit_vei_id"] = None
                    st.rerun()

            if veiculos_db:
                with st.expander(f"Gerenciar Veículos ({len(veiculos_db)})", expanded=True):
                    for v in veiculos_db:
                        vid = v["id_veiculo"]
                        lv1, lv2, lv3 = st.columns([5.8, 0.88, 0.88], vertical_alignment="center")
                        lv1.markdown(
                            f"**{escape(str(v['descricao_marca']))}** <span style='color:var(--slate, #64748B);font-size:0.78rem;'>| Placa: {escape(fmt.placa(v['placa']))} | {escape(str(v.get('tipo_veiculo') or '-'))}</span>",
                            unsafe_allow_html=True,
                        )
                        if lv2.button("Editar", key=f"ed_v_{vid}", width="stretch"):
                            st.session_state["confirm_ed_vei"] = vid
                            st.session_state["confirm_dl_vei"] = None
                            st.rerun()
                        if lv3.button("Excluir", key=f"dl_v_{vid}", width="stretch"):
                            st.session_state["_excluir_vei"] = dict(v)
                            st.session_state["confirm_dl_vei"] = vid
                            st.session_state["confirm_ed_vei"] = None
                            st.rerun()

                        if st.session_state.get("confirm_ed_vei") == vid:
                            st.markdown(
                                f"<div class='confirm-box-edit'>Confirmar edição de <strong>{escape(str(v['descricao_marca']))} ({escape(fmt.placa(v['placa']))})</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar edição", key=f"ok_ed_v_{vid}", width="stretch"):
                                st.session_state["_original_vei"] = dict(v)
                                st.session_state["edit_vei_id"] = vid
                                st.session_state["confirm_ed_vei"] = None
                                st.rerun()
                            if b_no.button("Cancelar", key=f"no_ed_v_{vid}", width="stretch"):
                                st.session_state["confirm_ed_vei"] = None
                                st.rerun()

                        if st.session_state.get("confirm_dl_vei") == vid:
                            st.markdown(
                                f"<div class='confirm-box-del'>Excluir permanentemente <strong>{escape(str(v['descricao_marca']))} ({escape(fmt.placa(v['placa']))})</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar exclusão", key=f"ok_dl_v_{vid}", width="stretch"):
                                try:
                                    with escrita(SessionLocal, st.session_state) as db:
                                        obj = ficha_atual(db, Veiculo, vid, st.session_state.get("_excluir_vei"))
                                        if obj:
                                            db.delete(obj)
                                            confirmar(db, st.session_state, operacao="excluir_veiculo")
                                    st.session_state["confirm_dl_vei"] = None
                                    carregar_listas_base.clear()
                                    st.toast("Veículo excluído!", icon="🗑️")
                                    st.rerun()
                                except IntegrityError:
                                    st.error("Não é possível excluir: veículo já possui viagens vinculadas.")
                            if b_no.button("Cancelar", key=f"no_dl_v_{vid}", width="stretch"):
                                st.session_state["confirm_dl_vei"] = None
                                st.rerun()

        from views.parametros_veiculo import render_parametros_consumo
        render_parametros_consumo(veiculos_db)

    # ----------------------------------------------------------------------
    # ABA 3: CLIENTES CONTRATANTES
    # ----------------------------------------------------------------------
    with tab_cli:
        with st.container(border=True):
            st.markdown('<div class="card-faeg-expansao"></div>', unsafe_allow_html=True)
            st.markdown(
                "<div class='cadastro-titulo'>"
                "<i class='fa-solid fa-building'></i> Cadastro de Clientes Contratantes</div>",
                unsafe_allow_html=True,
            )

            edit_cli_id = st.session_state.get("edit_cli_id", None)
            cli_edit_obj = st.session_state.get("_original_cli") if edit_cli_id else None

            if cli_edit_obj:
                st.markdown(
                    f"<div class='edit-banner-pill'>Editando Cliente: {escape(str(cli_edit_obj['razao_social']))}</div>",
                    unsafe_allow_html=True,
                )

            prefixo_cli = f"cad_cli_{edit_cli_id or 'novo'}_{st.session_state.get('versao_cad_cli', 0)}"
            # Campos reativos para consultar o CEP sem submeter o cadastro.
            with st.container():
                cc1, cc2 = st.columns(2)
                c_razao = cc1.text_input(
                    "Razão Social *",
                    key=f"{prefixo_cli}_razao",
                    placeholder="Ex: Indústria Metalúrgica Suzano Ltda",
                    value=cli_edit_obj["razao_social"] if cli_edit_obj else "",
                )
                c_fantasia = cc2.text_input(
                    "Nome Fantasia",
                    key=f"{prefixo_cli}_fantasia",
                    placeholder="Ex: MetalSuzano",
                    value=(cli_edit_obj.get("nome_fantasia") or "") if cli_edit_obj else "",
                )

                cc3, cc4, cc5 = st.columns([1.6, 1.4, 1.0])
                c_doc = cc3.text_input(
                    "CNPJ / CPF *",
                    key=f"{prefixo_cli}_doc",
                    placeholder="CPF ou CNPJ",
                    value=fmt.documento(cli_edit_obj.get("cnpj_cpf")) if cli_edit_obj else "",
                )
                c_ie = cc4.text_input(
                    "Inscrição Estadual",
                    key=f"{prefixo_cli}_ie",
                    placeholder="Isento ou número IE",
                    value=(cli_edit_obj.get("inscricao_estadual") or "") if cli_edit_obj else "",
                )
                c_prazo = cc5.number_input(
                    "Prazo Pgto (Dias)",
                    key=f"{prefixo_cli}_prazo",
                    min_value=0,
                    step=5,
                    value=to_int(cli_edit_obj.get("prazo_pagamento_dias"), 30) if cli_edit_obj else 30,
                )

                cc6, cc7, cc8 = st.columns([1.6, 1.3, 1.8])
                c_resp = cc6.text_input(
                    "Responsável",
                    key=f"{prefixo_cli}_responsavel",
                    placeholder="Ex: Mariana Costa",
                    value=(cli_edit_obj.get("responsavel_comercial") or "") if cli_edit_obj else "",
                )
                c_tel = cc7.text_input(
                    "Telefone",
                    key=f"{prefixo_cli}_telefone",
                    placeholder="(11) 4748-9000",
                    value=fmt.telefone(cli_edit_obj.get("telefone_comercial")) if cli_edit_obj else "",
                )
                c_email = cc8.text_input(
                    "E-mail",
                    key=f"{prefixo_cli}_email",
                    placeholder="contato@empresa.com.br",
                    value=(cli_edit_obj.get("email_financeiro") or "") if cli_edit_obj else "",
                )

                c_cep, c_end, c_cid, c_uf = campos_endereco(
                    "cliente", prefixo_cli, cli_edit_obj, consultar_cep)

                c_obs = st.text_area(
                    "Observações internas", key=f"{prefixo_cli}_observacao", max_chars=1000,
                    value=(cli_edit_obj or {}).get("observacao_interna") or "",
                    help="O aviso aparece ao selecionar o cadastro. Não entra na mensagem do motorista.",
                ).strip() or None
                btn_txt_cli = "Atualizar Cliente" if cli_edit_obj else "Cadastrar Cliente"
                if st.button(btn_txt_cli, key=f"{prefixo_cli}_salvar", width="stretch"):
                    if not c_razao.strip() or not c_doc.strip():
                        st.error("Preencha Razão Social e CNPJ / CPF.")
                    elif c_cep and not digitos(c_cep):
                        st.error(INVALIDO)
                    else:
                        try:
                            with cadastro_conferido(SessionLocal, Cliente, clientes_db,
                                                    edit_cli_id, cnpj_cpf=c_doc) as db:
                                if cli_edit_obj:
                                    obj_c = ficha_atual(db, Cliente, edit_cli_id, cli_edit_obj)
                                    if obj_c is None:
                                        raise RevisarCadastro("Registro indisponível. Confira a lista antes de editar.")
                                    obj_c.observacao_interna = c_obs
                                    obj_c.razao_social = c_razao.strip()
                                    obj_c.nome_fantasia = c_fantasia.strip() if c_fantasia.strip() else None
                                    obj_c.cnpj_cpf = fmt.para_gravar(c_doc, obj_c.cnpj_cpf, fmt.documento)
                                    obj_c.inscricao_estadual = c_ie.strip()
                                    obj_c.responsavel_comercial = c_resp.strip()
                                    obj_c.telefone_comercial = fmt.para_gravar(c_tel, obj_c.telefone_comercial, fmt.telefone)
                                    obj_c.email_financeiro = c_email.strip()
                                    obj_c.prazo_pagamento_dias = to_int(c_prazo, 30)
                                    obj_c.cep = c_cep.strip()
                                    obj_c.endereco_completo = c_end.strip()
                                    obj_c.cidade = c_cid.strip()
                                    obj_c.uf = c_uf.strip().upper()
                                else:
                                    db.add(
                                        Cliente(
                                            observacao_interna=c_obs,
                                            razao_social=c_razao.strip(),
                                            nome_fantasia=c_fantasia.strip() if c_fantasia.strip() else None,
                                            cnpj_cpf=fmt.documento(c_doc.strip()),
                                            inscricao_estadual=c_ie.strip(),
                                            responsavel_comercial=c_resp.strip(),
                                            telefone_comercial=fmt.telefone(c_tel.strip()),
                                            email_financeiro=c_email.strip(),
                                            prazo_pagamento_dias=to_int(c_prazo, 30),
                                            cep=c_cep.strip(),
                                            endereco_completo=c_end.strip(),
                                            cidade=c_cid.strip(),
                                            uf=c_uf.strip().upper(),
                                        )
                                    )
                                confirmar(db, st.session_state, operacao="cliente")
                            st.session_state["edit_cli_id"] = None
                            carregar_listas_base.clear()
                            st.session_state["versao_cad_cli"] = st.session_state.get("versao_cad_cli", 0) + 1
                            st.toast("Cliente salvo com sucesso!", icon="✅")
                            st.rerun()
                        except RevisarCadastro as erro:
                            _avisar_revisao(erro)
                        except IntegrityError:
                            st.error("CNPJ / CPF já cadastrado para outro cliente.")

            if cli_edit_obj:
                if st.button("Cancelar Edição de Cliente", key="cancel_ed_cli", width="stretch"):
                    st.session_state["edit_cli_id"] = None
                    st.rerun()

            if clientes_db:
                with st.expander(f"Gerenciar Clientes ({len(clientes_db)})", expanded=True):
                    for c in clientes_db:
                        cid = c["id_cliente"]
                        lc1, lc2, lc3 = st.columns([5.8, 0.88, 0.88], vertical_alignment="center")
                        ft_txt = f" ({c['nome_fantasia']})" if c.get("nome_fantasia") else ""
                        cid_txt = f" — {c['cidade']}/{c['uf']}" if (c.get("cidade") or c.get("uf")) else ""
                        lc1.markdown(
                            f"**{escape(str(c['razao_social']))}**{escape(str(ft_txt))} <span style='color:var(--slate, #64748B);font-size:0.78rem;'>| Doc: {escape(fmt.documento(c['cnpj_cpf']))}{escape(str(cid_txt))}</span>",
                            unsafe_allow_html=True,
                        )
                        if lc2.button("Editar", key=f"ed_c_{cid}", width="stretch"):
                            st.session_state["confirm_ed_cli"] = cid
                            st.session_state["confirm_dl_cli"] = None
                            st.rerun()
                        if lc3.button("Excluir", key=f"dl_c_{cid}", width="stretch"):
                            st.session_state["_excluir_cli"] = dict(c)
                            st.session_state["confirm_dl_cli"] = cid
                            st.session_state["confirm_ed_cli"] = None
                            st.rerun()

                        if st.session_state.get("confirm_ed_cli") == cid:
                            st.markdown(
                                f"<div class='confirm-box-edit'>Confirmar edição de <strong>{escape(str(c['razao_social']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar edição", key=f"ok_ed_c_{cid}", width="stretch"):
                                st.session_state["_original_cli"] = dict(c)
                                st.session_state["edit_cli_id"] = cid
                                st.session_state["confirm_ed_cli"] = None
                                st.rerun()
                            if b_no.button("Cancelar", key=f"no_ed_c_{cid}", width="stretch"):
                                st.session_state["confirm_ed_cli"] = None
                                st.rerun()

                        if st.session_state.get("confirm_dl_cli") == cid:
                            st.markdown(
                                f"<div class='confirm-box-del'>Excluir permanentemente <strong>{escape(str(c['razao_social']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar exclusão", key=f"ok_dl_c_{cid}", width="stretch"):
                                try:
                                    with escrita(SessionLocal, st.session_state) as db:
                                        obj = ficha_atual(db, Cliente, cid, st.session_state.get("_excluir_cli"))
                                        if obj:
                                            db.delete(obj)
                                            confirmar(db, st.session_state, operacao="excluir_cliente")
                                    st.session_state["confirm_dl_cli"] = None
                                    carregar_listas_base.clear()
                                    st.toast("Cliente excluído!", icon="🗑️")
                                    st.rerun()
                                except IntegrityError:
                                    st.error("Não é possível excluir: cliente já possui viagens ou locais vinculados.")
                            if b_no.button("Cancelar", key=f"no_dl_c_{cid}", width="stretch"):
                                st.session_state["confirm_dl_cli"] = None
                                st.rerun()

    # ----------------------------------------------------------------------
    # ABA 4: LOCAIS DE COLETA E ENTREGA
    # ----------------------------------------------------------------------
    with tab_loc:
        with st.container(border=True):
            st.markdown('<div class="card-faeg-azul"></div>', unsafe_allow_html=True)
            st.markdown(
                "<div class='cadastro-titulo'>"
                "<i class='fa-solid fa-map-location-dot'></i> Locais de Coleta e Entrega</div>",
                unsafe_allow_html=True,
            )

            edit_loc_id = st.session_state.get("edit_loc_id", None)
            loc_edit_obj = st.session_state.get("_original_loc") if edit_loc_id else None

            if loc_edit_obj:
                st.markdown(
                    f"<div class='edit-banner-pill'>Editando Local: {escape(str(loc_edit_obj['nome_local']))}</div>",
                    unsafe_allow_html=True,
                )

            cli_vinc_ops = {0: "Nenhum (Local Geral / Independente)"}
            for c in clientes_db:
                ft = f" ({c['nome_fantasia']})" if c.get("nome_fantasia") else ""
                cli_vinc_ops[c["id_cliente"]] = f"#{c['id_cliente']} · {c['razao_social']}{ft}"

            idx_cli_vinc = (
                list(cli_vinc_ops.keys()).index(loc_edit_obj["id_cliente"])
                if loc_edit_obj and loc_edit_obj.get("id_cliente") in cli_vinc_ops
                else 0
            )
            l_cli_id = st.selectbox(
                "Cliente / Transportadora Correspondente (Opcional)",
                options=list(cli_vinc_ops.keys()),
                index=idx_cli_vinc,
                format_func=lambda x: cli_vinc_ops[x],
                key=f"cad_loc_cli_{edit_loc_id or 'new'}",
            )

            aviso(cli_map_cad.get(l_cli_id), "Cliente")
            ll1, ll2 = st.columns([3.5, 2.5])
            l_nome = ll1.text_input(
                "Nome do Local / CD *",
                placeholder="Ex: CD Dunlop Guarulhos",
                value=loc_edit_obj["nome_local"] if loc_edit_obj else "",
                key=f"cad_loc_nome_{edit_loc_id or 'new'}",
            )
            tipos_loc = ["CD / Armazém", "Fábrica", "Loja / Varejo", "Porto / Aeroporto", "Cliente Final", "Outros"]
            idx_tl = (
                tipos_loc.index(loc_edit_obj["tipo_instalacao"])
                if loc_edit_obj and loc_edit_obj.get("tipo_instalacao") in tipos_loc
                else 0
            )
            l_tipo = ll2.selectbox(
                "Tipo de Instalação",
                tipos_loc,
                index=idx_tl,
                key=f"cad_loc_tipo_{edit_loc_id or 'new'}",
            )

            l_cep, l_end, l_cid, l_uf = campos_endereco(
                "local", edit_loc_id or "new", loc_edit_obj, consultar_cep)
            l_contato = st.text_input(
                "Contato / Portaria",
                placeholder="Nome / Telefone",
                value=fmt.telefone(loc_edit_obj.get("contato_portaria")) if loc_edit_obj else "",
                key=f"cad_loc_cont_{edit_loc_id or 'new'}",
            )

            opcoes_rest = ["Não há restrição", "Horário Comercial", "Outros"]
            rest_atual = (
                (loc_edit_obj.get("restricao_horario") or "Não há restrição")
                if loc_edit_obj
                else "Não há restrição"
            )
            if rest_atual in ["Não há restrição", "Horário Comercial"]:
                idx_rest = opcoes_rest.index(rest_atual)
                rest_custom_init = ""
            else:
                idx_rest = 2
                rest_custom_init = rest_atual

            lr1, lr2 = st.columns([2.8, 3.2])
            l_rest_sel = lr1.selectbox(
                "Restrição de Horário",
                opcoes_rest,
                index=idx_rest,
                key=f"cad_loc_rest_{edit_loc_id or 'new'}",
            )
            eh_outros_rest = l_rest_sel == "Outros"
            l_rest_manual = lr2.text_input(
                "Horário Manual (se Outros)",
                value=rest_custom_init if eh_outros_rest else "",
                placeholder="Ex: 08:00 às 17:00" if eh_outros_rest else "Selecione 'Outros' ao lado",
                disabled=not eh_outros_rest,
                key=f"cad_loc_rest_man_{edit_loc_id or 'new'}",
            )

            l_obs = st.text_area(
                "Observações internas", key=f"cad_loc_obs_{edit_loc_id or 'new'}", max_chars=1000,
                value=(loc_edit_obj or {}).get("observacao_interna") or "",
                help="O aviso aparece ao selecionar o cadastro. Não entra na mensagem do motorista.",
            ).strip() or None
            btn_txt_loc = "Atualizar Local" if loc_edit_obj else "Cadastrar Local"
            if st.button(btn_txt_loc, key="btn_salvar_local", width="stretch"):
                if not l_nome.strip():
                    st.error("Preencha o Nome do Local / CD.")
                elif l_cep and not digitos(l_cep):
                    st.error(INVALIDO)
                elif eh_outros_rest and not l_rest_manual.strip():
                    st.error("Informe manualmente a restrição de horário.")
                else:
                    restricao_final = l_rest_manual.strip() if eh_outros_rest else l_rest_sel
                    with escrita(SessionLocal, st.session_state) as db:
                        conferir_local(db, edit_loc_id, l_nome, l_cli_id or None, l_tipo,
                                       l_cep, l_end, l_cid, l_uf)
                        if loc_edit_obj:
                            obj_l = ficha_atual(db, Local, edit_loc_id, loc_edit_obj)
                            if obj_l:
                                obj_l.observacao_interna = l_obs
                                obj_l.id_cliente = l_cli_id if l_cli_id != 0 else None
                                obj_l.nome_local = l_nome.strip()
                                obj_l.tipo_instalacao = l_tipo
                                obj_l.cep = l_cep.strip()
                                obj_l.endereco_completo = l_end.strip()
                                obj_l.cidade = l_cid.strip()
                                obj_l.uf = l_uf.strip().upper()
                                obj_l.contato_portaria = fmt.para_gravar(l_contato, obj_l.contato_portaria, fmt.telefone)
                                obj_l.restricao_horario = restricao_final
                        else:
                            db.add(
                                Local(
                                    observacao_interna=l_obs,
                                    id_cliente=l_cli_id if l_cli_id != 0 else None,
                                    nome_local=l_nome.strip(),
                                    tipo_instalacao=l_tipo,
                                    cep=l_cep.strip(),
                                    endereco_completo=l_end.strip(),
                                    cidade=l_cid.strip(),
                                    uf=l_uf.strip().upper(),
                                    contato_portaria=fmt.telefone(l_contato.strip()),
                                    restricao_horario=restricao_final,
                                )
                            )
                        confirmar(db, st.session_state, operacao="local")
                    st.session_state["edit_loc_id"] = None
                    for wk in list(st.session_state.keys()):
                        if wk.startswith("cad_loc_"):
                            del st.session_state[wk]
                    st.session_state.pop("_endereco_local_novo", None)
                    carregar_listas_base.clear()
                    st.toast("Local salvo com sucesso!", icon="✅")
                    st.rerun()

            if loc_edit_obj:
                if st.button("Cancelar Edição de Local", key="cancel_ed_loc", width="stretch"):
                    st.session_state["edit_loc_id"] = None
                    st.rerun()

            if locais_db:
                with st.expander(f"Gerenciar Locais ({len(locais_db)})", expanded=True):
                    revisar = [l for l in locais_db if revisar_local(l)]
                    if revisar:
                        st.caption(f"{len(revisar)} locais com dados de acesso a conferir.")
                        if st.checkbox("Mostrar pendências dos locais", key="cad_revisar_locais"):
                            for local in revisar:
                                st.text(f"#{local['id_local']} · {local['nome_local']} · " +
                                        ", ".join(revisar_local(local)))
                    for l in locais_db:
                        lid = l["id_local"]
                        ll_1, ll_2, ll_3 = st.columns([5.8, 0.88, 0.88], vertical_alignment="center")
                        cid_l_txt = f" ({l['cidade']}/{l['uf']})" if (l.get("cidade") or l.get("uf")) else ""
                        cli_l = cli_map_cad.get(l.get("id_cliente"))
                        cli_tag = f" [Cli: {cli_l['razao_social']}]" if cli_l else ""
                        ll_1.markdown(
                            f"**#{l['id_local']} · {escape(str(l['nome_local']))}**{escape(str(cid_l_txt))} <span style='color:var(--slate, #64748B);font-size:0.78rem;'>| {escape(str(l.get('restricao_horario') or 'Sem restrição'))}{escape(str(cli_tag))}</span>",
                            unsafe_allow_html=True,
                        )
                        if ll_2.button("Editar", key=f"ed_l_{lid}", width="stretch"):
                            st.session_state["confirm_ed_loc"] = lid
                            st.session_state["confirm_dl_loc"] = None
                            st.rerun()
                        if ll_3.button("Excluir", key=f"dl_l_{lid}", width="stretch"):
                            st.session_state["_excluir_loc"] = dict(l)
                            st.session_state["confirm_dl_loc"] = lid
                            st.session_state["confirm_ed_loc"] = None
                            st.rerun()

                        if st.session_state.get("confirm_ed_loc") == lid:
                            st.markdown(
                                f"<div class='confirm-box-edit'>Confirmar edição de <strong>{escape(str(l['nome_local']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar edição", key=f"ok_ed_l_{lid}", width="stretch"):
                                st.session_state["_original_loc"] = dict(l)
                                st.session_state["edit_loc_id"] = lid
                                st.session_state["confirm_ed_loc"] = None
                                st.rerun()
                            if b_no.button("Cancelar", key=f"no_ed_l_{lid}", width="stretch"):
                                st.session_state["confirm_ed_loc"] = None
                                st.rerun()

                        if st.session_state.get("confirm_dl_loc") == lid:
                            st.markdown(
                                f"<div class='confirm-box-del'>Excluir permanentemente <strong>{escape(str(l['nome_local']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar exclusão", key=f"ok_dl_l_{lid}", width="stretch"):
                                try:
                                    with escrita(SessionLocal, st.session_state) as db:
                                        obj = ficha_atual(db, Local, lid, st.session_state.get("_excluir_loc"))
                                        if obj:
                                            db.delete(obj)
                                            confirmar(db, st.session_state, operacao="excluir_local")
                                    st.session_state["confirm_dl_loc"] = None
                                    carregar_listas_base.clear()
                                    st.toast("Local excluído!", icon="🗑️")
                                    st.rerun()
                                except IntegrityError:
                                    st.error("Não é possível excluir: local já está vinculado a viagens.")
                            if b_no.button("Cancelar", key=f"no_dl_l_{lid}", width="stretch"):
                                st.session_state["confirm_dl_loc"] = None
                                st.rerun()

    # ----------------------------------------------------------------------
    # ABA 5: FORNECEDORES E POSTOS
    # ----------------------------------------------------------------------
    with tab_forn:
        with st.container(border=True):
            st.markdown('<div class="card-faeg-azul"></div>', unsafe_allow_html=True)
            st.markdown(
                "<div class='cadastro-titulo'>"
                "<i class='fa-solid fa-gas-pump'></i> Fornecedores e Postos</div>",
                unsafe_allow_html=True,
            )

            edit_forn_id = st.session_state.get("edit_forn_id", None)
            forn_edit_obj = st.session_state.get("_original_forn") if edit_forn_id else None

            if forn_edit_obj:
                st.markdown(
                    f"<div class='edit-banner-pill'>Editando Fornecedor: {escape(str(forn_edit_obj['nome_fantasia']))}</div>",
                    unsafe_allow_html=True,
                )

            prefixo_forn = f"cad_forn_{edit_forn_id or 'novo'}_{st.session_state.get('versao_cad_forn', 0)}"
            with st.form("form_cad_forn", clear_on_submit=False, enter_to_submit=False):
                fn1, fn2 = st.columns(2)
                f_razao = fn1.text_input(
                    "Razão Social",
                    key=f"{prefixo_forn}_razao",
                    placeholder="Ex: Auto Posto Graal Ltda",
                    value=(forn_edit_obj.get("razao_social") or "") if forn_edit_obj else "",
                )
                f_fantasia = fn2.text_input(
                    "Nome Fantasia *",
                    key=f"{prefixo_forn}_fantasia",
                    placeholder="Ex: Posto Graal Dutra",
                    value=forn_edit_obj["nome_fantasia"] if forn_edit_obj else "",
                )

                fc1, fc2 = st.columns(2)
                f_cnpj = fc1.text_input(
                    "CNPJ",
                    key=f"{prefixo_forn}_cnpj",
                    placeholder="12.ABC.345/0001-90",
                    value=fmt.documento(forn_edit_obj.get("cnpj"), "cnpj") if forn_edit_obj else "",
                )
                idx_cat_f = (
                    CATEGORIAS_DESPESA_FORNECEDOR.index(forn_edit_obj["categoria_servico"])
                    if forn_edit_obj and forn_edit_obj.get("categoria_servico") in CATEGORIAS_DESPESA_FORNECEDOR
                    else 0
                )
                f_cat = fc2.selectbox("Categoria", CATEGORIAS_DESPESA_FORNECEDOR,
                                      index=idx_cat_f, key=f"{prefixo_forn}_categoria")

                fc3, fc4 = st.columns([4, 1.5])
                f_cid = fc3.text_input(
                    "Cidade",
                    key=f"{prefixo_forn}_cidade",
                    placeholder="Ex: Resende",
                    value=(forn_edit_obj.get("cidade") or "") if forn_edit_obj else "",
                )
                f_uf = fc4.text_input(
                    "UF",
                    key=f"{prefixo_forn}_uf",
                    max_chars=2,
                    placeholder="RJ",
                    value=(forn_edit_obj.get("uf") or "") if forn_edit_obj else "",
                )

                f_obs = st.text_area(
                    "Observações internas", key=f"{prefixo_forn}_observacao", max_chars=1000,
                    value=(forn_edit_obj or {}).get("observacao_interna") or "",
                    help="O aviso aparece ao selecionar o cadastro. Não entra na mensagem do motorista.",
                ).strip() or None
                btn_txt_forn = "Atualizar Fornecedor" if forn_edit_obj else "Cadastrar Fornecedor"
                if st.form_submit_button(btn_txt_forn, width="stretch"):
                    if not f_fantasia.strip():
                        st.error("Preencha o Nome Fantasia do fornecedor.")
                    else:
                        try:
                            with cadastro_conferido(SessionLocal, Fornecedor, fornecedores_db,
                                                    edit_forn_id, cnpj=f_cnpj) as db:
                                if not f_cnpj.strip():
                                    conferir_fornecedor_sem_cnpj(
                                        db, edit_forn_id, f_fantasia, f_razao, f_cat, f_cid, f_uf)
                                if forn_edit_obj:
                                    obj_f = ficha_atual(db, Fornecedor, edit_forn_id, forn_edit_obj)
                                    if obj_f is None:
                                        raise RevisarCadastro("Registro indisponível. Confira a lista antes de editar.")
                                    obj_f.observacao_interna = f_obs
                                    obj_f.razao_social = f_razao.strip() if f_razao.strip() else None
                                    obj_f.nome_fantasia = f_fantasia.strip()
                                    obj_f.cnpj = fmt.para_gravar(f_cnpj, obj_f.cnpj, fmt.documento, "cnpj") or None
                                    obj_f.categoria_servico = f_cat
                                    obj_f.cidade = f_cid.strip()
                                    obj_f.uf = f_uf.strip().upper()
                                else:
                                    db.add(
                                        Fornecedor(
                                            observacao_interna=f_obs,
                                            razao_social=f_razao.strip() if f_razao.strip() else None,
                                            nome_fantasia=f_fantasia.strip(),
                                            cnpj=fmt.documento(f_cnpj.strip(), "cnpj") or None,
                                            categoria_servico=f_cat,
                                            cidade=f_cid.strip(),
                                            uf=f_uf.strip().upper(),
                                        )
                                    )
                                confirmar(db, st.session_state, operacao="fornecedor")
                            st.session_state["edit_forn_id"] = None
                            carregar_listas_base.clear()
                            st.session_state["versao_cad_forn"] = st.session_state.get("versao_cad_forn", 0) + 1
                            st.toast("Fornecedor salvo com sucesso!", icon="✅")
                            st.rerun()
                        except RevisarCadastro as erro:
                            _avisar_revisao(erro)
                        except IntegrityError:
                            st.error("CNPJ já cadastrado para outro fornecedor.")

            if forn_edit_obj:
                if st.button("Cancelar Edição de Fornecedor", key="cancel_ed_forn", width="stretch"):
                    st.session_state["edit_forn_id"] = None
                    st.rerun()

            if fornecedores_db:
                with st.expander(f"Gerenciar Fornecedores ({len(fornecedores_db)})", expanded=True):
                    for f in fornecedores_db:
                        fid = f["id_fornecedor"]
                        lf1, lf2, lf3 = st.columns([5.8, 0.88, 0.88], vertical_alignment="center")
                        rz_f_txt = f" ({f['razao_social']})" if f.get("razao_social") else ""
                        lf1.markdown(
                            f"**{escape(str(f['nome_fantasia']))}**{escape(str(rz_f_txt))} <span style='color:var(--slate, #64748B);font-size:0.78rem;'>| {escape(str(f.get('categoria_servico') or '-'))}</span>",
                            unsafe_allow_html=True,
                        )
                        if lf2.button("Editar", key=f"ed_f_{fid}", width="stretch"):
                            st.session_state["confirm_ed_forn"] = fid
                            st.session_state["confirm_dl_forn"] = None
                            st.rerun()
                        if lf3.button("Excluir", key=f"dl_f_{fid}", width="stretch"):
                            st.session_state["_excluir_forn"] = dict(f)
                            st.session_state["confirm_dl_forn"] = fid
                            st.session_state["confirm_ed_forn"] = None
                            st.rerun()

                        if st.session_state.get("confirm_ed_forn") == fid:
                            st.markdown(
                                f"<div class='confirm-box-edit'>Confirmar edição de <strong>{escape(str(f['nome_fantasia']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar edição", key=f"ok_ed_f_{fid}", width="stretch"):
                                st.session_state["_original_forn"] = dict(f)
                                st.session_state["edit_forn_id"] = fid
                                st.session_state["confirm_ed_forn"] = None
                                st.rerun()
                            if b_no.button("Cancelar", key=f"no_ed_f_{fid}", width="stretch"):
                                st.session_state["confirm_ed_forn"] = None
                                st.rerun()

                        if st.session_state.get("confirm_dl_forn") == fid:
                            st.markdown(
                                f"<div class='confirm-box-del'>Excluir permanentemente <strong>{escape(str(f['nome_fantasia']))}</strong>?</div>",
                                unsafe_allow_html=True,
                            )
                            b_ok, b_no = st.columns(2)
                            if b_ok.button("Confirmar exclusão", key=f"ok_dl_f_{fid}", width="stretch"):
                                try:
                                    with escrita(SessionLocal, st.session_state) as db:
                                        obj = ficha_atual(db, Fornecedor, fid, st.session_state.get("_excluir_forn"))
                                        if obj:
                                            db.delete(obj)
                                            confirmar(db, st.session_state, operacao="excluir_fornecedor")
                                    st.session_state["confirm_dl_forn"] = None
                                    carregar_listas_base.clear()
                                    st.toast("Fornecedor excluído!", icon="🗑️")
                                    st.rerun()
                                except IntegrityError:
                                    st.error("Não é possível excluir: fornecedor já possui despesas vinculadas.")
                            if b_no.button("Cancelar", key=f"no_dl_f_{fid}", width="stretch"):
                                st.session_state["confirm_dl_forn"] = None
                                st.rerun()

    render_navegacao_rodape(10, MENU_ITENS)
