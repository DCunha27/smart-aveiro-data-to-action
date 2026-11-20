"""Procura calibrada: rotas candidatas -> routeSampler contra as contagens medidas -> viagens.

1. Candidatas: muitas rotas aleatórias, umas com origem na fronteira da caixa, outras internas.
2. routeSampler: escolhe e repete candidatas até as contagens por aresta baterem com o medido.
3. Redução a viagens (origem, destino, partida): o percurso é decidido na simulação, por
   reencaminhamento, igual na base e nos cenários.

Uso:
    python -m model.build_demand [semente]
"""
from __future__ import annotations

import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from .common import CORRIDAS, REDE_BASE, correr, ferramenta
from .medido import fluxos_medidos

FIM_S = 4500                    # 15 min de aquecimento + 1 hora
CANDIDATAS = 6000               # por conjunto (fronteira e internas)


def candidatas(pasta: Path, semente: int) -> list[Path]:
    """Dois conjuntos de rotas candidatas: origens na fronteira e origens internas."""
    saida = []
    for nome, fringe in (("fronteira", 20), ("internas", 1)):
        rotas = pasta / f"cand_{nome}_s{semente}.rou.xml"
        if not rotas.exists():
            correr(ferramenta("randomTrips.py") + [
                "-n", REDE_BASE, "-o", pasta / f"cand_{nome}_s{semente}.trips.xml", "-r", rotas,
                "-b", 0, "-e", FIM_S, "-p", FIM_S / CANDIDATAS, "--fringe-factor", fringe,
                "--min-distance", 200, "--seed", semente * 10 + fringe, "--prefix", nome[0], "--validate",
            ])
        saida.append(rotas)
    return saida


def contagens(medidos: dict[str, dict], destino: Path, excluir: set[str] = frozenset()) -> int:
    """Ficheiro edgeData com as contagens-alvo do período simulado (veíc/h x duração)."""
    horas = FIM_S / 3600
    linhas = [f'    <edge id="{e}" entered="{v["veic_h"] * horas:.1f}"/>'
              for e, v in sorted(medidos.items()) if e not in excluir]
    destino.write_text(f'<data>\n  <interval id="ponta" begin="0" end="{FIM_S}">\n'
                       + "\n".join(linhas) + "\n  </interval>\n</data>\n", encoding="utf-8")
    return len(linhas)


def amostrar(rotas: list[Path], alvo: Path, destino: Path, semente: int) -> None:
    correr(ferramenta("routeSampler.py") + [
        "-r", ",".join(str(r) for r in rotas), "--edgedata-files", alvo, "--edgedata-attribute", "entered",
        "-o", destino, "--optimize", "full", "--seed", semente,
        "--mismatch-output", destino.with_suffix(".mismatch.xml"),
    ])


def para_viagens(rotas: Path, destino: Path) -> int:
    """Rotas amostradas -> viagens só com origem, destino e partida, por ordem de partida."""
    viagens = []
    for v in ET.parse(rotas).getroot().iter("vehicle"):
        arestas = v.find("route").get("edges").split()
        viagens.append((float(v.get("depart")), v.get("id"), arestas[0], arestas[-1]))
    viagens.sort()
    destino.write_text("<routes>\n" + "\n".join(
        f'  <trip id="{i}" depart="{t:.2f}" from="{a}" to="{b}"/>' for t, i, a, b in viagens) + "\n</routes>\n",
        encoding="utf-8")
    return len(viagens)


def calibrar(pasta: Path, semente: int, medidos: dict[str, dict] | None = None,
             excluir: set[str] = frozenset(), nome: str = "calibrada") -> tuple[Path, dict]:
    """Devolve o ficheiro de viagens calibradas e um resumo (viagens, arestas-alvo, segundos)."""
    pasta.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    medidos = medidos if medidos is not None else fluxos_medidos()
    alvo = pasta / f"{nome}_s{semente}.contagens.xml"
    n_alvo = contagens(medidos, alvo, excluir)
    rotas = pasta / f"{nome}_s{semente}.rou.xml"
    amostrar(candidatas(pasta, semente), alvo, rotas, semente)
    viagens = pasta / f"{nome}_s{semente}.trips.xml"
    n = para_viagens(rotas, viagens)
    return viagens, {"viagens": n, "arestas_alvo": n_alvo, "segundos": round(time.time() - t0)}


def main() -> None:
    semente = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    viagens, resumo = calibrar(CORRIDAS / "procura", semente)
    print(viagens, resumo)


if __name__ == "__main__":
    main()
