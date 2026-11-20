"""Endpoints da API sobre os dados reais."""
import json
import sys
import time
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from ingest.common import PARQUET  # noqa: E402

if not (PARQUET / "crossings.parquet").exists():
    pytest.skip("sem Parquet: correr `python -m ingest.build`", allow_module_level=True)

from fastapi.testclient import TestClient  # noqa: E402

from api.main import app  # noqa: E402

cliente = TestClient(app)
CENARIO = json.loads((RAIZ / "contracts" / "cenario.exemplo.json").read_text(encoding="utf-8"))


def esperar(ident: str) -> dict:
    for _ in range(100):
        r = cliente.get(f"/results/{ident}").json()
        if r["estado"] != "a_correr":
            return r
        time.sleep(0.2)
    raise AssertionError("cenário não terminou")


def test_network():
    g = cliente.get("/network").json()
    assert len(g["features"]) == 1436
    assert sum(f["properties"]["cobertura"] == "medido" for f in g["features"]) > 80
    assert g["features"][0]["geometry"]["type"] == "LineString"


def test_diagnosis():
    d = cliente.get("/diagnosis").json()
    assert d["passadeiras"][0]["valor"] == 137.1 and d["passadeiras"][0]["posicao"] == 1
    assert len(d["parques"]) == 10


def test_cenario_resultado_e_ficha(monkeypatch, tmp_path):
    # O caso C corre o SUMO durante minutos: aqui fica um resultado pendente no lugar dele.
    import api.main
    from diagnose import casos
    monkeypatch.setattr(api.main, "CACHE", tmp_path)          # cache limpa em cada corrida
    monkeypatch.setattr(api.main, "resultado_c", lambda cen: casos.resultado("C", [], None, [], cen)
                        | {"metodo": "sumo", "estado": "pendente"})
    r = cliente.post("/scenarios", json=CENARIO)
    assert r.status_code == 202
    ident = r.json()["id"]
    estado = esperar(ident)
    assert estado["estado"] == "ok"
    assert [x["caso"] for x in estado["resultados"]] == ["P", "C"]
    assert estado["resultados"][1]["estado"] == "pendente"
    assert cliente.post("/scenarios", json=CENARIO).json() == {"id": ident, "estado": "ok"}   # cache
    html = cliente.get(f"/sheet/{ident}").text
    assert "encurtado em 50%" in html and "pelo menos 137" in html and "14,5 km/h" in html


def test_dados_da_interface():
    g = cliente.get("/cases/P/grid").json()
    assert [x["reducao_pct"] for x in g][:3] == [0, 5, 10]
    assert {x["reducao_pct"]: x["peoes_dia"] for x in g}[50] == 44 and g[0]["peoes_dia"] == 137
    assert set(cliente.get("/pilot/provas").json()) == {"P_placebo", "P_efeito_injetado", "V_placebo"}
    d = cliente.get("/diagnosis").json()
    assert d["passadeiras"][0]["detalhe"]["coordenadas"] and d["parques"][0]["detalhe"]["coordenadas"]


def test_casos_para_a_interface():
    v = cliente.get("/cases/V").json()
    periodos = {x["periodo"]: x for x in v["detalhe"]["periodos"]}
    assert (periodos["00–06h"]["n"], periodos["00–06h"]["pct_acima_30"], periodos["00–06h"]["pct_acima_39"]) == (7080, 59.5, 28.5)
    assert (periodos["16–20h"]["n"], periodos["16–20h"]["pct_acima_39"]) == (66540, 8.2)
    assert len(v["detalhe"]["noites_pct_acima_39"]) == 7
    assert cliente.get("/cases/X").status_code == 404
    c = cliente.get("/cases/C")
    if c.status_code == 200:                                    # só existe depois de `python -m run.sumo_c`
        arestas = c.json()["arestas"]
        assert all(len(a["geometria"]) >= 2 and "acima_do_ruido" in a for a in arestas)
        assert sum(a["fechada"] for a in arestas) >= 6


def test_cenario_invalido():
    mau = {"nome": "x", "janela": {"tipo_dia": "util", "hora": 17},
           "alteracoes": [{"tipo": "vermelho_pedonal", "passadeiras": ["0011') or 1=1 --"], "fator": 0.5}]}
    assert cliente.post("/scenarios", json=mau).status_code == 422
    assert cliente.get("/results/naoexiste").status_code == 404


@pytest.mark.parametrize("caso,texto", [("P", "Piloto reversível"), ("V", "28,5%"), ("E", "64 dos 264")])
def test_fichas_por_omissao(caso, texto):
    r = cliente.get(f"/sheet/{caso}")
    assert r.status_code == 200 and texto in r.text


def test_monitor_de_piloto():
    assert cliente.get("/pilot/P").json()["veredicto"] == "nao_mexeu"
    assert cliente.get("/pilot/P", params={"injetar": "mde"}).json()["veredicto"] == "mexeu"
    assert cliente.get("/pilot/V").json()["veredicto"] == "mexeu"
    assert cliente.get("/pilot/P", params={"antes": "ontem,hoje"}).status_code == 422
    assert cliente.get("/pilot/E").status_code == 404
