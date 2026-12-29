"""Somente dados fictícios. Repetir com o helper de PostgreSQL temporário."""
from io import BytesIO

import pytest
from PIL import Image
from pypdf import PdfWriter

from database.models import RecebimentoFrete, RecebimentoConjunto, Viagem
from faeg_app import comprovantes, gravacao as g, recebimento_conjunto as rc
from faeg_app.recebimentos import assinatura
from tests.test_gravacao import DIA, fabrica, simultaneos, pagar, tela_recebimentos
from tests.test_controles_financeiros import outro


def imagem(formato="PNG"):
    buffer = BytesIO()
    Image.new("RGB", (80, 25), "blue").save(buffer, format=formato)
    return buffer.getvalue()


def pdf():
    arquivo = BytesIO()
    escritor = PdfWriter()
    escritor.add_blank_page(width=120, height=50)
    escritor.write(arquivo)
    return arquivo.getvalue()


def lista(abrir):
    with abrir() as db:
        return list(rc.em_aberto(db).values())


def gravar(abrir, itens, valores=None, total=50000, ref="PAGAMENTO-1", anexo=None, forma="Pix"):
    estado = {}
    with g.escrita(abrir, estado) as db:
        grupo = rc.registrar_conjunto(db, 1, itens, valores or rc.distribuir(itens, total),
                                     total, DIA, forma, ref, anexo)
        g.confirmar(db, estado)
        return grupo


def contagens(abrir):
    with abrir() as db:
        return (db.query(RecebimentoConjunto).count(),
                db.query(RecebimentoFrete).filter_by(cancelado=False).count())


@pytest.mark.parametrize("nome,conteudo,tipo", [
    ("teste.png", imagem(), "image/png"), ("teste.jpeg", imagem("JPEG"), "image/jpeg"),
    ("teste.JPG", imagem("JPEG"), "image/jpeg"), ("teste.pdf", pdf(), "application/pdf")])
def test_unico_arquivo_por_pagamento(fabrica, nome, conteudo, tipo):
    outro(fabrica)
    anexo = comprovantes.validar(nome, conteudo)
    numero = gravar(fabrica, lista(fabrica), {1:30000, 2:20000}, anexo=anexo)
    with fabrica() as db:
        grupo = db.get(RecebimentoConjunto, numero)
        assert grupo.arquivo == conteudo and grupo.tipo_arquivo == tipo
        assert grupo.valor_total == 500
        parcelas = db.query(RecebimentoFrete).filter_by(id_conjunto=numero).all()
        assert sorted(r.valor_recebido for r in parcelas) == [200,300]
    assert [f.saldo for f in lista(fabrica)] == [20000,30000]
    with pytest.raises(g.Conflito, match="arquivo"):
        gravar(fabrica, lista(fabrica), ref="OUTRA", anexo=anexo)
    assert contagens(fabrica) == (1,2)


@pytest.mark.parametrize("nome,dados", [("x.pdf",b""), ("x.jpg",pdf()), ("x.png",b"invalido"),
                                       ("x.html",imagem()), ("x.pdf",b"%PDF-1.4\\n%%EOF")])
def test_anexo_invalido(nome,dados):
    with pytest.raises(g.Conflito):
        comprovantes.validar(nome,dados)


def test_limite_arquivo():
    with pytest.raises(g.Conflito, match="5 MB"):
        comprovantes.validar("x.png", b"A"*(comprovantes.LIMITE+1))


def test_pagamento_parcial_sem_anexo_e_com_centavos(fabrica):
    outro(fabrica)
    itens = lista(fabrica)
    assert rc.distribuir(itens, 60001) == {1:50000,2:10001}
    gravar(fabrica, itens, total=60001, forma="Transferência")
    assert [f.saldo for f in lista(fabrica)] == [39999]
    with fabrica() as db:
        assert not db.query(RecebimentoConjunto).one().arquivo
    with pytest.raises(g.Conflito,match="referência"):
        gravar(fabrica, lista(fabrica), total=100, ref=" pagamento-1 ")
    assert contagens(fabrica) == (1,2)


@pytest.mark.parametrize("valores",[{1:0,2:50000},{1:100,2:49999},{1:50001,2:1},{1:20000,2:30001}])
def test_nao_grava_soma_errada_ou_acima_do_saldo(fabrica,valores):
    outro(fabrica)
    with pytest.raises(g.Conflito):
        gravar(fabrica,lista(fabrica),valores)
    assert contagens(fabrica) == (0,0)


def test_cliente_diferente_ou_frete_repetido(fabrica):
    outro(fabrica, mesmo_cliente=False)
    vista = lista(fabrica)
    for itens in (vista, [vista[0],vista[0]]):
        with pytest.raises(g.Conflito):
            gravar(fabrica, itens, {1:30000,2:20000})
    assert contagens(fabrica) == (0,0)


def test_cancelado_fora_da_selecao_e_edicao_simultanea(fabrica):
    outro(fabrica)
    vista = lista(fabrica)
    with fabrica.begin() as db:
        db.get(Viagem,2).status_viagem = "Cancelada"
    assert [f.id for f in lista(fabrica)] == [1]
    with pytest.raises(g.Conflito,match="mudou"):
        gravar(fabrica, vista, {1:30000,2:20000})
    assert contagens(fabrica) == (0,0)


def test_pagamento_de_outra_aba_bloqueia_conjunto(fabrica):
    outro(fabrica)
    vista = lista(fabrica)
    pagar(fabrica,"OUTRO")
    with pytest.raises(g.Conflito,match="mudou"):
        gravar(fabrica, vista, {1:30000,2:20000})
    assert contagens(fabrica) == (0,1)


def test_concorrencia_mesmo_pix_conjuntos_diferentes(fabrica):
    for i in (2,3,4):
        outro(fabrica, numero=i)
    vista = lista(fabrica)
    simultaneos(lambda i: gravar(fabrica, vista[2*i:2*i+2], total=60000,ref=("pix 001","PIX001")[i]))
    assert contagens(fabrica) == (1,2)


def test_concorrencia_mesmos_fretes(fabrica):
    outro(fabrica)
    vista = lista(fabrica)
    simultaneos(lambda i: gravar(fabrica, vista, total=60000, ref="teste"+str(i)))
    assert contagens(fabrica) == (1,2)


def test_falha_na_segunda_parcela_desfaz_tudo(fabrica,monkeypatch):
    outro(fabrica)
    real = rc.registrar
    def falha(db,i,*args,**kw):
        if i == 2:
            assert db.query(RecebimentoFrete).count() == 1
            raise OSError("falha fictícia")
        return real(db,i,*args,**kw)
    monkeypatch.setattr(rc, "registrar", falha)
    with pytest.raises(OSError):
        gravar(fabrica, lista(fabrica), total=60000, anexo=comprovantes.validar("teste.pdf",pdf()))
    assert contagens(fabrica) == (0,0)


def test_estorno_integral_com_historico(fabrica):
    outro(fabrica)
    numero = gravar(fabrica, lista(fabrica),total=60000,anexo=comprovantes.validar("a.png",imagem()))
    with fabrica() as db:
        revisao = assinatura(db.query(RecebimentoFrete).all())
    with g.escrita(fabrica,{}) as db:
        rc.cancelar_conjunto(db,numero,1,revisao,"Revisão fictícia")
        g.confirmar(db,{})
    assert contagens(fabrica) == (1,0)
    assert [f.saldo for f in lista(fabrica)] == [50000,50000]
    with fabrica() as db:
        assert db.get(RecebimentoConjunto,numero).arquivo == imagem()
    with pytest.raises(g.Conflito):
        with g.escrita(fabrica,{}) as db:
            rc.cancelar_conjunto(db,numero,1,revisao,"Aba antiga")


def test_interface_anexar_e_revisar(fabrica,monkeypatch):
    outro(fabrica)
    app = tela_recebimentos(fabrica,monkeypatch)
    app.segmented_control[0].set_value("Receber vários fretes").run()
    def clicar(sufixo):
        next(b for b in app.button if str(b.key).endswith("_"+sufixo)).click().run()
        assert not app.error and not app.exception
    app.number_input[0].set_value(650.)
    app.text_input[0].set_value("GRUPO-1")
    app.file_uploader[0].upload("ficticio.png",imagem(),"image/png")
    clicar("todos")
    assert [n.value for n in app.number_input] == [650.,500.,150.]
    clicar("revisar")
    assert contagens(fabrica) == (0,0)
    app.text_input[0].set_value("GRUPO-2").run()
    assert not any(str(b.key).endswith("_confirmar") for b in app.button)
    clicar("revisar")
    clicar("confirmar")
    assert any(d.label == "Baixar comprovante" for d in app.download_button)
    assert contagens(fabrica) == (1,2)
    g.limpar_consultas()
