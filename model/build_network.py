"""Rede base do corredor: OSM da caixa -> plain-XML -> base.net.xml.

Os ficheiros plain-XML (model/net/base.*.xml) são a fonte da rede: ficam versionados e
cada cenário é um patch sobre eles, para os identificadores de aresta não mudarem.

Uso:
    python -m model.build_network            # usa o OSM em cache, se existir
    python -m model.build_network --osm      # volta a descarregar o OSM
"""
from __future__ import annotations

import sys
import urllib.request

import sumolib

from .common import CAIXA, OSM, PLAIN, REDE, REDE_BASE, SUMO_HOME, binario, correr

OVERPASS = "https://overpass-api.de/api/map?bbox={},{},{},{}"
PLAIN_SUFIXOS = ("nod", "edg", "con", "tll")


def descarregar_osm() -> None:
    OSM.parent.mkdir(parents=True, exist_ok=True)
    pedido = urllib.request.Request(OVERPASS.format(*CAIXA), headers={"User-Agent": "sumo-osm-client"})
    with urllib.request.urlopen(pedido, timeout=180) as r:
        OSM.write_bytes(r.read())


def osm_para_plain() -> None:
    """Importa o OSM (só vias para automóveis) e escreve os ficheiros plain-XML."""
    REDE.mkdir(parents=True, exist_ok=True)
    correr([
        binario("netconvert"), "--osm-files", OSM,
        "--type-files", SUMO_HOME / "data" / "typemap" / "osmNetconvert.typ.xml",
        "--keep-edges.by-vclass", "passenger", "--remove-edges.isolated",
        "--geometry.remove", "--roundabouts.guess", "--ramps.guess",
        "--junctions.join", "--junctions.corner-detail", "5",
        "--tls.guess-signals", "--tls.discard-simple", "--tls.join", "--tls.default-type", "static",
        "--output.street-names", "--output.original-names", "--no-turnarounds.except-deadend",
        "--plain-output-prefix", PLAIN, "--no-warnings",
    ])


def plain_para_rede(prefixo=PLAIN, destino=REDE_BASE) -> None:
    """Compila a rede a partir do plain-XML (é este passo que os cenários repetem)."""
    correr([
        binario("netconvert"),
        "--node-files", f"{prefixo}.nod.xml", "--edge-files", f"{prefixo}.edg.xml",
        "--connection-files", f"{prefixo}.con.xml", "--tllogic-files", f"{prefixo}.tll.xml",
        "--no-turnarounds.except-deadend", "--output.street-names", "--output.original-names",
        "-o", destino, "--no-warnings",
    ])


def resumo(caminho=REDE_BASE) -> dict:
    rede = sumolib.net.readNet(str(caminho))
    arestas = [e for e in rede.getEdges() if e.allows("passenger")]
    return {"arestas": len(arestas), "nos": len(rede.getNodes()), "semaforos": len(rede.getTrafficLights()),
            "km": round(sum(e.getLength() for e in arestas) / 1000, 1)}


def main() -> None:
    if "--osm" in sys.argv or not OSM.exists():
        descarregar_osm()
        print(f"OSM descarregado: {OSM.stat().st_size // 1024} KiB")
    osm_para_plain()
    plain_para_rede()
    print(resumo())


if __name__ == "__main__":
    main()
