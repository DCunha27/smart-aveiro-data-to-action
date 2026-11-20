"""Modo replay: a API só com os JSON de results/, sem Parquet nem SUMO.

Corre mesmo numa máquina sem os dados, porque results/ está versionado.
"""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from fastapi.testclient import TestClient  # noqa: E402

import api.main  # noqa: E402
from diagnose.casos import FATORES_GRELHA  # noqa: E402


@pytest.fixture()
def cliente(monkeypatch):
    monkeypatch.setenv("AKATON_REPLAY", "1")

    def proibido(*a, **k):
        raise AssertionError("o modo replay não pode tocar no Parquet")
    # Qualquer cálculo ao vivo falha o teste: em replay só se leem ficheiros.
    for nome in ("diagnostico", "rede"):
        monkeypatch.setattr(api.main, nome, proibido)
    for nome in ("caso_p", "caso_v", "caso_e", "grelha_p", "correr"):
        monkeypatch.setattr(api.main.casos, nome, proibido)
    for nome in ("provas", "monitor"):
        monkeypatch.setattr(api.main.piloto, nome, proibido)
    return TestClient(api.main.app)


def test_tudo_o_que_a_interface_pede(cliente):
    d = cliente.get("/diagnosis").json()
    assert d["passadeiras"][0]["valor"] == 137.1
    assert len(cliente.get("/network").json()["features"]) == 1436
    assert len(cliente.get("/cases/P/grid").json()) == len(FATORES_GRELHA)
    assert cliente.get("/pilot/provas").json()["P_placebo"]["veredicto"] == "nao_mexeu"
    assert "periodos" in cliente.get("/cases/V").json()["detalhe"]
    assert cliente.get("/cases/C").json()["caso"] == "C"
    assert cliente.get("/cases/E").json()["caso"] == "E"
    t = cliente.get("/traffic/hours").json()
    assert len(t["horas"]) == 24 and len(t["segmentos"]) > 100
    assert all(len(s["estado"]) == 24 for s in t["segmentos"])


@pytest.mark.parametrize("caso", ["P", "V", "E", "C"])
def test_fichas(cliente, caso):
    assert cliente.get(f"/sheet/{caso}").status_code == 200


@pytest.mark.parametrize("fator", FATORES_GRELHA)
def test_ficha_de_cada_posicao_do_cursor(cliente, fator):
    r = cliente.get("/sheet/P", params={"fator": fator})
    assert r.status_code == 200
    if fator < 1:
        assert f"encurtado em {round((1 - fator) * 100)}%" in r.text


def test_o_que_precisa_de_dados_diz_que_nao_ha(cliente):
    assert cliente.get("/pilot/P").status_code == 503
    assert cliente.get("/sheet/P", params={"fator": 0.42}).status_code == 404      # fator não pré-calculado
    cen = json.loads((RAIZ / "contracts" / "cenario.exemplo.json").read_text(encoding="utf-8"))
    cen["nome"] = "cenário que ninguém calculou"
    assert cliente.post("/scenarios", json=cen).status_code == 503
    assert cliente.post("/scenarios", json=cen).status_code == 503      # e não fica registado como "a_correr"
