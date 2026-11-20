"""Confronta o M1/M2 com os "Números que o M1/M2 têm de reproduzir" do CLAUDE.md.

Uso:
    python -m diagnose.verificar      # tabela esperado / obtido; sai com 1 se algum falhar
"""
from __future__ import annotations

import json
import sys

from ingest.common import DERIVED

from .ranking import abrir, esperas, ocupacao, velocidade


def numeros() -> list[tuple[str, object, object]]:
    """(nome, esperado, obtido)."""
    c = abrir()
    rel = json.loads((DERIVED / "ingest_report.json").read_text(encoding="utf-8"))
    v = velocidade(c, "r.nome = 'Avenida 25 de Abril'")[0]
    e = esperas(c, "passadeira in ('0011','0012')")
    o = ocupacao(c)
    return [
        ("roadsegments: linhas no CSV", 1_682_214, rel["roadsegments_linhas_brutas"]),
        ("roadsegments: segmentos com dados", 542, rel["segmentos_com_dados"]),
        ("roadsegments: segmentos com >= 1 000 observações", 115, rel["segmentos_1000_obs"]),
        ("Av. 25 de Abril: troços de limite 30", 8, v["trocos"]),
        ("Av. 25 de Abril: travessias (linhas do CSV)", 215_057, v["n_com_duplicados"]),
        ("Av. 25 de Abril: % acima de 30 km/h", 36.1, v["pct_acima_30"]),
        ("Av. 25 de Abril: % acima de 39 km/h", 12.0, v["pct_acima_39"]),
        ("Av. 25 de Abril, 0-6h: % acima de 30 km/h", 59.5, v["pct_acima_30_madrugada"]),
        ("Av. 25 de Abril, 0-6h: % acima de 39 km/h", 28.5, v["pct_acima_39_madrugada"]),
        ("Cruzamento 0011+0012: travessias", 13_857, e["n"]),
        ("Cruzamento 0011+0012: com espera medida", 8_109, e["medidas"]),
        ("Cruzamento 0011+0012: espera > 30 s", 960, e["acima_30s"]),
        ("Cruzamento 0011+0012: espera > 45 s", 571, e["acima_45s"]),
        ("Estacionamento: lugares", 264, sum(x["lugares"] for x in o)),
        ("Estacionamento: dispositivos", 10, len(o)),
        ("Estacionamento: afinações de debouncing", 9, min(x["afinacoes"] for x in o)),
        ("Estacionamento: pico mínimo (%)", 38, min(x["pico_min_pct"] for x in o)),
        ("Estacionamento: pico máximo (%)", 83, max(x["pico_max_pct"] for x in o)),
    ]


def main() -> None:
    falhas = 0
    for nome, esperado, obtido in numeros():
        ok = esperado == obtido
        falhas += not ok
        print(f"[{'OK' if ok else 'DIFERENTE'}] {nome}: esperado {esperado}, obtido {obtido}")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
