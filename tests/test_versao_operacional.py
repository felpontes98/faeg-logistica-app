"""Regressões de publicação. Respostas simuladas, sem consulta externa."""
import json
import re
import zlib
from unittest.mock import Mock

import pytest

from faeg_app import cep
from faeg_app.filtros import clientes_sem_margem
from faeg_app.versao import identificacao


def test_versao_identificavel():
    assert re.fullmatch(r"F03 · \d{4}\.\d\d\.\d\d · [a-f0-9]{12}", identificacao())


def test_viacep_envia_somente_o_cep(monkeypatch):
    cliente = Mock()
    monkeypatch.setattr(cep, "HTTPSConnection", cliente)
    resposta = cliente.return_value.getresponse.return_value
    resposta.status = 200
    resposta.read.return_value = json.dumps(dict(cep="00000-039", localidade="Zeta", uf="MG")).encode()
    ficha = cep.Endereco({"endereco_completo": "Texto manual"})
    ficha.consultar("00000-039", cep.consultar_viacep, {})
    assert ficha.valores == dict(cidade="Zeta", uf="MG", endereco_completo="Texto manual")
    cliente.assert_called_once_with("viacep.com.br", timeout=3)
    cliente.return_value.request.assert_called_once_with(
        "GET", "/ws/00000039/json/", headers={"Accept": "application/json"})
    cliente.return_value.close.assert_called_once()


@pytest.mark.parametrize("status,corpo", [(302, b""), (500, b""), (200, b"{"), (200, b"X" * 16385)])
def test_viacep_indisponivel_sem_redirecionar(monkeypatch, status, corpo):
    cliente = Mock()
    monkeypatch.setattr(cep, "HTTPSConnection", cliente)
    resposta = cliente.return_value.getresponse.return_value
    resposta.status = status
    resposta.read.return_value = corpo
    ficha = cep.Endereco({"cidade": "Zeta"})
    ficha.consultar("00000-039", cep.consultar_viacep, {})
    assert ficha.aviso == cep.INDISPONIVEL and ficha.valores["cidade"] == "Zeta"
    assert cliente.return_value.request.call_count == 1
    cliente.return_value.close.assert_called_once()


def test_margem_mista_sem_afetar_outro_cliente():
    viagens = [dict(cliente=c, tipo_viagem=t, financeiro_legado_ambiguo=a) for c, t, a in (
        ("Alfa", "Individual", False), ("Alfa", "Ciclo", False),
        ("Beta", "Individual", False), ("Gama", "Individual", True))]
    assert clientes_sem_margem(viagens) == {"Alfa", "Gama"}
    assert not clientes_sem_margem(viagens[:1])


def test_relatorio_individual_preserva_nome_e_cem_despesas(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    from faeg_app.reporting import gerar_pdf_relatorio
    resumo = dict.fromkeys(
        ("codigo id_frete cliente ciclo motorista veiculo origem destino tipo_viagem frete_info "
         "status km_real_fmt receita_fmt despesa_fmt resultado_fmt custo_km_fmt margem_fmt "
         "parcelas_previstas_fmt recebido_real_fmt saldo_receber_fmt").split(), "Amostra")
    resumo.update(cliente="Empresa de teste com muitas filiais e entregas na FilialSul",
                  saldo_receber_fmt="R$ 700,00", resultado_fmt="R$ 900,00")
    itens = [dict(tipo="Pedágio", desc=f"Comprovante fictício de passagem no Terminal{i:03d}",
                  qtd=1, unit_fmt="R$ 1,00", total_fmt="R$ 1,00") for i in range(100)]
    arquivo = gerar_pdf_relatorio(resumo, itens)
    paginas = [zlib.decompress(b) for b in re.findall(rb"stream\n(.*?)\nendstream", arquivo, re.S)]
    assert len(paginas) > 1 and b"FilialSul" in paginas[0]
    assert b"R$ 700,00" in paginas[0] and b"R$ 900,00" in paginas[0]
    assert re.findall(rb"Terminal(\d{3})", b"".join(paginas)) == [
        f"{i:03d}".encode() for i in range(100)]
