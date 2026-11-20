"""O que os sensores mediram, por aresta SUMO: é o alvo da calibração e da validação."""
from __future__ import annotations

import math

import duckdb

from ingest.common import PARQUET, p

from . import segment_edge

HORA = 17           # 17-18h em dia útil: a ponta maior


def fluxos_medidos() -> dict[str, dict]:
    """veíc/h às 17-18h em dia útil por aresta SUMO (fonte única, corrigido pelo fator do dispositivo).

    Vários segmentos na mesma aresta: fica o máximo. Correspondências de confiança baixa ficam de fora.
    """
    por_segmento = {(s, d): (v, rua) for s, d, v, rua in duckdb.execute(f"""
        select segmento, sentido_corredor, avg(h), any_value(nome) from (
            select f.segmento, sentido_corredor, dia, sum(n) / any_value(fator) h, any_value(r.nome) nome
            from '{p(PARQUET / "edge_flows.parquet")}' f join '{p(PARQUET / "ref_segments.parquet")}' r using (segmento)
            where hour(janela) = {HORA} and dayofweek(janela) between 1 and 5 and fator is not null
            group by 1, 2, 3 having bool_and(disponivel))
        group by 1, 2""").fetchall()}
    saida: dict[str, dict] = {}
    for x in segment_edge.ler():
        v = por_segmento.get((x["segmento"], int(x["sentido_corredor"])))
        if v and x["confianca"] != "baixa" and v[0] > saida.get(x["aresta_sumo"], {"veic_h": -1})["veic_h"]:
            saida[x["aresta_sumo"]] = {"veic_h": v[0], "segmento": x["segmento"],
                                       "sentido": int(x["sentido_corredor"]), "rua": v[1]}
    return saida


def geh(m: float, c: float) -> float:
    return math.sqrt(2 * (m - c) ** 2 / (m + c)) if m + c > 0 else 0.0
