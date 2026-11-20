"""Utilitários comuns ao M1 e M2: ligação DuckDB e leitura de Extended JSON."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import duckdb

RAIZ = Path(__file__).resolve().parents[1]
RAW = RAIZ / "data" / "raw"
PARQUET = RAIZ / "data" / "parquet"
DERIVED = RAIZ / "data" / "derived"

# Limiares de velocidade em m/s (as câmaras já estão em m/s: NÃO converter).
V30 = 8.333          # 30 km/h
V39 = 10.833         # 39 km/h = limite + 30%


def ligar() -> duckdb.DuckDBPyConnection:
    """Ligação em memória, com limite de RAM e relógio em UTC.

    O fuso é fixado em UTC para que hour(ts) dê o mesmo em qualquer máquina
    (os factos foram medidos em UTC; em novembro Lisboa = UTC).
    """
    c = duckdb.connect()
    c.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4; SET TimeZone='UTC'")
    return c


def p(caminho: Path) -> str:
    """Caminho em forma que o DuckDB aceita dentro de uma string SQL."""
    return str(caminho).replace("\\", "/").replace("'", "''")


def num(k: str, col: str = "documentJson") -> str:
    """Número em Extended JSON: $numberDouble, $numberInt ou literal."""
    return (
        f"cast(coalesce(json_extract_string({col},'$.{k}.\"$numberDouble\"'),"
        f"json_extract_string({col},'$.{k}.\"$numberInt\"'),"
        f"json_extract_string({col},'$.{k}')) as double)"
    )


def ts(col: str = "eventTimestamp") -> str:
    """Data em Extended JSON: $date.$numberLong em milissegundos."""
    return (
        f"to_timestamp(cast(json_extract_string({col},"
        f"'$.\"$date\".\"$numberLong\"') as bigint)/1000)"
    )


def txt(k: str, col: str = "documentJson") -> str:
    return f"json_extract_string({col},'$.{k}')"


def ler_csv(caminho: Path) -> str:
    """read_csv em streaming, tudo como texto (nunca pandas)."""
    return (
        f"read_csv('{p(caminho)}', header=true, all_varchar=true, "
        f"quote='\"', escape='\"', max_line_size=10000000)"
    )


def filtro_datas(desde: str | None, ate: str | None, col: str = "ts") -> str:
    """Cláusula WHERE para o intervalo [desde, ate[ em UTC."""
    partes = []
    if desde:
        partes.append(f"{col} >= cast('{desde}' as timestamptz)")   # a sessão está em UTC
    if ate:
        partes.append(f"{col} < cast('{ate}' as timestamptz)")
    return (" where " + " and ".join(partes)) if partes else ""


def segmentos_referencia(raw: Path) -> list[tuple]:
    """RoadSegment.csv -> (segmento, nome, comprimento_m, oneway, vias, vmax_ms,
    lon0, lat0, lon1, lat1)."""
    csv.field_size_limit(10**9)
    linhas = []
    with open(raw / "reference-entities" / "RoadSegment.csv", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            co = json.loads(r["location"])["coordinates"]
            comp = 0.0
            for (x1, y1), (x2, y2) in zip(co, co[1:]):
                comp += math.hypot(
                    (x2 - x1) * math.cos(math.radians(y1)) * 111320, (y2 - y1) * 110540
                )
            linhas.append((
                r["entityId"], r["name"], comp, r["oneway"] == "true",
                float(r["totalLaneNumber"]),
                float(json.loads(r["maxAllowedVelocity"])[0]),
                co[0][0], co[0][1], co[-1][0], co[-1][1], json.dumps(co),
            ))
    return linhas
