"""Proteção de abas antigas, alterações manuais e troca de conta."""
from unittest.mock import MagicMock

import pytest

from faeg_app import virada as v
from faeg_app.gravacao import Conflito, PENDENTE
from tests.test_virada import conexao, instalar, PREPARO


@pytest.mark.parametrize("anterior", ["origem", "manutencao", "producao", "homologacao", None])
def test_nao_importa_ficha_anterior_e_mantem_edicao_liberada(monkeypatch, anterior):
    s = {"_conta_faeg": "alfa", "_periodo_faeg": anterior, "viagem_ativa_id": 13,
         "form_data": {"cliente": "fictício"}, "_copia": {"codigo": "outra-base"}}
    prov = instalar(monkeypatch, conexao(), s, {"migracao_manual": PREPARO})
    v.exigir_liberacao(prov)
    assert s["_conta_faeg"] == "alfa" and s["_periodo_faeg"] == "producao"
    assert not {"viagem_ativa_id", "form_data", "_copia"}.intersection(s)
    s["form_data"] = {"cliente": "teste"}
    v.exigir_liberacao(prov)
    assert s["form_data"] == {"cliente": "teste"}


def test_pendencia_anterior_nao_e_apagada_nem_reaplicada(monkeypatch):
    s = {"_conta_faeg": "alfa", "_periodo_faeg": "origem", PENDENTE: {"codigo": "ficticio"}}
    prov = instalar(monkeypatch, conexao(), s, {"migracao_manual": PREPARO})
    monkeypatch.setattr(v.st, "warning", MagicMock())
    with pytest.raises(RuntimeError, match="bloqueio"):
        v.exigir_liberacao(prov)
    assert s[PENDENTE]["codigo"] == "ficticio" and "_liberacao_faeg" not in s


@pytest.mark.parametrize("mudanca", ["backup", "pausa", "conta", "papel", "fase", "sem_marcador"])
def test_abas_anteriores_nao_confirmam(monkeypatch, mudanca):
    s, cfg, con = {"_conta_faeg": "alfa"}, dict(PREPARO), conexao()
    prov = instalar(monkeypatch, con, s, {"migracao_manual": cfg})
    v.exigir_liberacao(prov)
    monkeypatch.setattr(v, "_contrato_valido", lambda c: True)
    sessao = MagicMock()
    sessao.connection.return_value = con
    v._proteger_gravacao(sessao)
    if mudanca == "backup":
        cfg["backup_sha256"] = "b"*64
    elif mudanca == "pausa":
        cfg["liberada"] = False
    elif mudanca == "conta":
        s["_conta_faeg"] = "beta"
    elif mudanca == "papel":
        monkeypatch.setattr(v, "_contrato_valido", lambda c: False)
    elif mudanca == "fase":
        s["_periodo_faeg"] = "origem"
    else:
        s.pop("_liberacao_faeg")
    with pytest.raises(Conflito, match="bloqueada"):
        v._proteger_gravacao(sessao)
