"""Casos P, V, E e monitor de piloto contra os factos medidos e os esquemas JSON."""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from ingest.common import PARQUET  # noqa: E402

if not (PARQUET / "crossings.parquet").exists():
    pytest.skip("sem Parquet: correr `python -m ingest.build`", allow_module_level=True)

import jsonschema  # noqa: E402

from diagnose import casos, piloto  # noqa: E402
from diagnose.ranking import abrir, diagnostico  # noqa: E402

CONTRATOS = RAIZ / "contracts"


def esquema(nome: str) -> dict:
    return json.loads((CONTRATOS / f"{nome}.schema.json").read_text(encoding="utf-8"))


def kpis(resultado: dict) -> dict:
    return {k["nome"]: k for k in resultado["kpis"]}


# Tabela do caso P em ARQUITETURA.md e FACTOS (sexta passagem): peões/dia > 30 s, % > 45 s, h/semana.
@pytest.mark.parametrize("fator,peoes,pct45,horas", [(0.75, 100, 3.8, 17.9), (0.5, 44, 0.9, 12.6), (0.33, 9, 0.0, 9.0)])
def test_caso_p(fator, peoes, pct45, horas):
    k = kpis(casos.caso_p(fator))
    assert (k["peoes_dia_espera_maior_30s"]["base"], k["pct_esperas_maior_45s"]["base"], k["horas_espera_semana"]["base"]) == (137, 7.0, 23.2)
    assert k["peoes_dia_espera_maior_30s"]["cenario"] == peoes
    assert k["pct_esperas_maior_45s"]["cenario"] == pct45
    assert k["horas_espera_semana"]["cenario"] == horas


def test_caso_p_banda_e_piloto():
    r = casos.caso_p(0.5)
    assert kpis(r)["peoes_dia_espera_maior_30s"]["banda"] == [44, 75]
    assert r["piloto"]["valor_hoje"] == 7.0 and r["piloto"]["alvo"] == 0.9
    assert 0.8 <= r["piloto"]["efeito_minimo_detetavel"][0] <= 1.1        # "cerca de 1 ponto"
    assert "14,5 km/h" in r["piloto"]["reversao"]


def test_modelo_de_mistura():
    m = {x["passadeira"]: x for x in casos.mistura(abrir(), ("0011", "0012"))}
    assert (m["0011"]["pct_espera"], m["0011"]["media_s"], m["0011"]["p95_s"]) == (36.2, 33.7, 90)
    assert (m["0012"]["pct_espera"], m["0012"]["media_s"], m["0012"]["p95_s"]) == (28.7, 24.7, 69)


def test_aproximacao_ao_cruzamento_p():
    a = casos.aproximacao_p(abrir())
    assert (a["fluxo"], a["fluxo_dp"], a["v_kmh"], a["v_dp"]) == (404, 50, 15.9, 0.7)


def test_caso_v():
    r = casos.caso_v()
    k = kpis(r)
    assert k["pct_acima_39kmh_madrugada"]["base"] == 28.5 and k["pct_acima_39kmh_madrugada"]["n"] == 7080
    assert k["passagens_noite_acima_39kmh"]["base"] == 289
    assert k["v85"]["base"] == 37
    assert all(x["cenario"] is None for x in r["kpis"])                   # o efeito não é estimado
    assert r["piloto"]["via_de_aprovacao"] == "deliberacao"


def test_noites_do_caso_v():
    n = casos.noites(abrir())
    assert n["por_noite"] == [25.2, 32.8, 43.6, 27.4, 28.2, 16.0, 27.0]
    assert (n["media"], n["dp"]) == (28.6, 8.4)


def test_caso_e():
    k = kpis(casos.caso_e())
    assert k["lugares_acima_da_necessidade"]["base"] == 64 and k["lugares_acima_da_necessidade"]["n"] == 264
    assert k["pico_de_ocupacao_maximo"]["banda"] == [38, 83]
    excedentes = {x["detalhe"]["dispositivo"]: x["detalhe"]["lugares_acima_da_necessidade"]
                  for x in diagnostico()["parques"]}
    assert excedentes == {"0001": 11, "0003": 7, "0004": 10, "0015": 0, "0022": 0,
                          "0028": 6, "0030": 1, "0033": 4, "0035": 10, "0038": 15}


def test_monitor_de_piloto():
    p = piloto.provas()
    # Placebo P: 7,02% (n=5 173) contra 7,08% (n=2 936): não dispara.
    assert (p["P_placebo"]["antes"]["valor"], p["P_placebo"]["antes"]["n"]) == (7.02, 5173)
    assert (p["P_placebo"]["depois"]["valor"], p["P_placebo"]["depois"]["n"]) == (7.08, 2936)
    assert p["P_placebo"]["veredicto"] == "nao_mexeu"
    # Efeito injetado do tamanho do mínimo detetável: dispara.
    assert p["P_efeito_injetado"]["veredicto"] == "mexeu"
    # Placebo V: 35,8% (n=2 430) contra 25,1% (n=4 535): dispara, por isso o piloto V exige 4 semanas e controlo.
    assert (p["V_placebo"]["antes"]["valor"], p["V_placebo"]["antes"]["n"]) == (35.76, 2430)
    assert (p["V_placebo"]["depois"]["valor"], p["V_placebo"]["depois"]["n"]) == (25.09, 4535)
    assert p["V_placebo"]["veredicto"] == "mexeu"


@pytest.mark.parametrize("gerar", [lambda: casos.caso_p(0.5), casos.caso_v, casos.caso_e], ids=["P", "V", "E"])
def test_resultados_respeitam_o_esquema(gerar):
    jsonschema.validate(gerar(), esquema("resultados"))


def test_exemplos_e_fixtures_respeitam_os_esquemas():
    le = lambda f: json.loads(f.read_text(encoding="utf-8"))
    jsonschema.validate(le(CONTRATOS / "resultados.exemplo.json"), esquema("resultados"))
    jsonschema.validate(le(CONTRATOS / "cenario.exemplo.json"), esquema("cenario"))
    jsonschema.validate(le(CONTRATOS / "medicoes_campo.exemplo.json"), esquema("medicoes_campo"))
    for f in (CONTRATOS / "fixtures").glob("resultados_*.json"):
        jsonschema.validate(le(f), esquema("resultados"))
    jsonschema.validate(json.loads(json.dumps(diagnostico(), default=str)), esquema("diagnosis"))


def test_transito_por_hora():
    from diagnose import trafego
    t = trafego.trafego_por_hora()
    horas = {x["hora"]: x for x in t["horas"]}
    assert max(horas, key=lambda h: horas[h]["veic_h"]) == 17                 # a ponta maior é às 17h
    assert horas[17]["pct_congestionado"] > horas[11]["pct_congestionado"]
    # Os peões por hora somam o total diário do caso P: 137 hoje, 44 com metade do tempo de resposta.
    # (as horas vêm arredondadas a uma casa, por isso a soma pode desviar-se uma unidade)
    assert abs(sum(x["peoes_espera"] for x in t["horas"]) - 137) <= 1
    assert abs(sum(x["peoes_espera_proposta"] for x in t["horas"]) - 44) <= 1
    assert trafego.estado(0.9) == "fluido" and trafego.estado(0.7) == "moderado" and trafego.estado(0.5) == "congestionado"


def test_cenario_de_exemplo_corre_o_caso_p():
    cen = json.loads((CONTRATOS / "cenario.exemplo.json").read_text(encoding="utf-8"))
    r = casos.correr(cen)
    assert [x["caso"] for x in r] == ["P"] and kpis(r[0])["peoes_dia_espera_maior_30s"]["cenario"] == 44
