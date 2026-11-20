"""Correspondência segmento do ATCLL -> aresta do SUMO, por distância e azimute.

Escreve contracts/segment_edge.csv com as colunas do contrato
(segmento, aresta_sumo, sentido_corredor, metodo, confianca) e três de diagnóstico.

sentido_corredor = directionLane. O sentido 0 segue a geometria do segmento: nos dados,
os troços de sentido único só têm sentido 0. O sentido 1 é a aresta em sentido contrário.

Uso:
    python -m model.segment_edge
"""
from __future__ import annotations

import csv
import json
import math

import duckdb
import sumolib

from ingest.common import DERIVED, PARQUET, p

from .common import REDE_BASE, SEGMENT_EDGE

DENSO = 1000            # travessias da fonte para o segmento entrar
RAIO_M = 30             # procura de arestas à volta de cada ponto do segmento
AMOSTRAS = (0.25, 0.5, 0.75)
COLUNAS = ["segmento", "aresta_sumo", "sentido_corredor", "metodo", "confianca",
           "distancia_m", "desvio_graus", "rua_osm"]


def segmentos_densos() -> list[tuple]:
    return duckdb.execute(f"""
        select s.segmento, s.sentido, r.nome, r.geometria
        from '{p(DERIVED / "segment_source.parquet")}' s join '{p(PARQUET / "ref_segments.parquet")}' r using (segmento)
        where s.segmento in (select segmento from '{p(DERIVED / "segment_source.parquet")}'
                             group by 1 having sum(n) >= {DENSO})
        order by 1, 2""").fetchall()


def ao_longo(pts: list, f: float) -> tuple:
    """Ponto a uma fração f do comprimento da linha e azimute (graus) nesse ponto."""
    comps = [math.dist(a, b) for a, b in zip(pts, pts[1:])]
    alvo = f * sum(comps)
    for (a, b), c in zip(zip(pts, pts[1:]), comps):
        if alvo <= c and c > 0:
            t = alvo / c
            return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])), math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        alvo -= c
    a, b = pts[-2], pts[-1]
    return b, math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))


def desvio(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def azimute_da_aresta(aresta, x: float, y: float) -> float:
    forma = aresta.getShape()
    pos = sumolib.geomhelper.polygonOffsetWithMinimumDistanceToPoint((x, y), forma)
    return ao_longo(forma, pos / max(sumolib.geomhelper.polyLength(forma), 1e-6))[1]


def corresponder(rede, geometria: list, sentido: int) -> dict | None:
    pts = [rede.convertLonLat2XY(lon, lat) for lon, lat in geometria]
    if sentido == 1:
        pts = pts[::-1]
    votos: dict[str, list] = {}
    for f in AMOSTRAS:
        (x, y), az = ao_longo(pts, f)
        for aresta, dist in rede.getNeighboringEdges(x, y, RAIO_M):
            if not aresta.allows("passenger"):
                continue
            dv = desvio(az, azimute_da_aresta(aresta, x, y))
            if dv <= 45:                                   # mesmo sentido de circulação
                votos.setdefault(aresta.getID(), []).append((dist, dv))
    if not votos:
        return None
    # A melhor aresta é a que apanha mais pontos do segmento; em empate, a mais próxima.
    melhor = min(votos, key=lambda k: (-len(votos[k]), sum(d for d, _ in votos[k]) / len(votos[k])))
    dist = sum(d for d, _ in votos[melhor]) / len(votos[melhor])
    dv = sum(a for _, a in votos[melhor]) / len(votos[melhor])
    pontos = len(votos[melhor])
    confianca = "alta" if dist <= 8 and dv <= 15 and pontos == len(AMOSTRAS) else "media" if dist <= 15 and dv <= 30 else "baixa"
    return {"aresta_sumo": melhor, "confianca": confianca, "distancia_m": round(dist, 1), "desvio_graus": round(dv),
            "rua_osm": rede.getEdge(melhor).getName()}


def construir() -> list[dict]:
    rede = sumolib.net.readNet(str(REDE_BASE))
    linhas = []
    for segmento, sentido, nome, geometria in segmentos_densos():
        m = corresponder(rede, json.loads(geometria), sentido)
        linhas.append({"segmento": segmento, "sentido_corredor": sentido, "metodo": "distancia+azimute",
                       **(m or {"aresta_sumo": "", "confianca": "sem_correspondencia", "distancia_m": "",
                                "desvio_graus": "", "rua_osm": ""}), "rua_atcll": nome})
    return linhas


def ler() -> list[dict]:
    with open(SEGMENT_EDGE, encoding="utf-8", newline="") as f:
        return [x for x in csv.DictReader(f) if x["aresta_sumo"]]


def main() -> None:
    linhas = construir()
    with open(SEGMENT_EDGE, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUNAS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)
    contagem: dict[str, int] = {}
    for x in linhas:
        contagem[x["confianca"]] = contagem.get(x["confianca"], 0) + 1
    print(f"{len(linhas)} pares segmento x sentido -> {len({x['aresta_sumo'] for x in linhas if x['aresta_sumo']})} arestas; {contagem}")
    for x in linhas:
        if x["confianca"] in ("baixa", "sem_correspondencia"):
            print(f"  rever: {x['segmento'][-5:]} sentido {x['sentido_corredor']} ({x['rua_atcll']}) -> "
                  f"{x['aresta_sumo'] or '—'} ({x['rua_osm']}) {x['distancia_m']} m, {x['desvio_graus']}°")


if __name__ == "__main__":
    main()
