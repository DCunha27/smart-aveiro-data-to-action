"""M3: rede, correspondência segmento-aresta, patch de cenário e resultado do caso C."""
import json
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

pytest.importorskip("sumo")
pytest.importorskip("sumolib")

from model import segment_edge  # noqa: E402
from model.common import REDE_BASE  # noqa: E402

if not REDE_BASE.exists():
    pytest.skip("sem rede: correr `python -m model.build_network`", allow_module_level=True)

import jsonschema  # noqa: E402
import sumolib  # noqa: E402

from run import sumo_c  # noqa: E402


def test_segment_edge():
    linhas = segment_edge.ler()
    assert len(linhas) >= 180
    assert sum(x["confianca"] == "alta" for x in linhas) / len(linhas) > 0.9
    rede = sumolib.net.readNet(str(REDE_BASE))
    assert all(rede.hasEdge(x["aresta_sumo"]) for x in linhas)
    # Teste de sentido: num segmento de dois sentidos, as duas arestas são diferentes.
    por_seg = {}
    for x in linhas:
        por_seg.setdefault(x["segmento"], set()).add(x["aresta_sumo"])
    dois = [s for s in por_seg if sum(x["segmento"] == s for x in linhas) == 2]
    assert all(len(por_seg[s]) == 2 for s in dois)


def test_cenario_mantem_os_identificadores_de_aresta(tmp_path):
    """O patch de sentido único não pode mudar os ids: é o que liga base, cenário e segment_edge.csv."""
    fechadas, sem_aresta = sumo_c.arestas_a_fechar(sumo_c.cenario_por_omissao())
    assert len(fechadas) >= 6 and not sem_aresta
    rede_cen = sumolib.net.readNet(str(sumo_c.fechar_arestas(fechadas, tmp_path / "cenario")))
    base = sumolib.net.readNet(str(REDE_BASE))
    ids = lambda rede: {e.getID() for e in rede.getEdges()}
    assert ids(rede_cen) == ids(base)
    assert all(not rede_cen.getEdge(e).allows("passenger") for e in fechadas)
    assert all(base.getEdge(e).allows("passenger") for e in fechadas)


def test_fluxos_medidos():
    m = sumo_c.fluxos_medidos()
    assert len(m) > 80 and max(v["veic_h"] for v in m.values()) < 3000


def test_resultado_do_caso_c_respeita_o_esquema():
    ficheiro = RAIZ / "results" / "caso_C.json"
    if not ficheiro.exists():
        pytest.skip("caso C por calcular: `python -m run.sumo_c`")
    r = json.loads(ficheiro.read_text(encoding="utf-8"))
    jsonschema.validate(r, json.loads((RAIZ / "contracts" / "resultados.schema.json").read_text(encoding="utf-8")))
    assert r["caso"] == "C" and r["metodo"] == "sumo"
    assert len(r["arestas"]) > 80
    # "passou" só com validação rotativa aprovada; senão o caso sai como ilustrativo.
    validacao = RAIZ / "results" / "validacao_C.json"
    aprovada = validacao.exists() and json.loads(validacao.read_text(encoding="utf-8"))["passou"]
    if not aprovada:
        assert r["validacao"] == "ilustrativo"


def test_contagens_e_reducao_a_viagens(tmp_path):
    from model import build_demand
    medidos = sumo_c.fluxos_medidos()
    fora = {e for e, v in medidos.items() if v["rua"] == "Avenida da Universidade"}
    assert fora
    n = build_demand.contagens(medidos, tmp_path / "c.xml", excluir=fora)
    assert n == len(medidos) - len(fora)
    texto = (tmp_path / "c.xml").read_text(encoding="utf-8")
    assert all(f'id="{e}"' not in texto for e in fora)        # a rua retirada não entra na calibração
    (tmp_path / "r.xml").write_text('<routes><vehicle id="b" depart="5.0"><route edges="x y z"/></vehicle>'
                                    '<vehicle id="a" depart="1.0"><route edges="p q"/></vehicle></routes>')
    assert build_demand.para_viagens(tmp_path / "r.xml", tmp_path / "t.xml") == 2
    viagens = (tmp_path / "t.xml").read_text(encoding="utf-8")
    assert viagens.index('id="a"') < viagens.index('id="b"') and 'from="x" to="z"' in viagens


def test_estatistica_da_validacao():
    from run import validar
    assert validar.wilson(7, 23) == [15.6, 50.9]
    assert validar.prob_melhor([0.1] * 20, [0.5] * 20) == 1.0
    assert validar.prob_melhor([0.5] * 20, [0.1] * 20) == 0.0
    ruas = validar.ruas_das_dobras(sumo_c.fluxos_medidos())
    assert len(ruas) == 4 and "Avenida 25 de Abril" not in ruas      # a rua do caso nunca é retirada
