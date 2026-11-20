"""Caminhos e utilitários do M3 (modelo SUMO do corredor). Serve só o caso C."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import sumo

RAIZ = Path(__file__).resolve().parents[1]
MODELO = RAIZ / "model"
OSM = MODELO / "osm" / "caixa.osm.xml"
REDE = MODELO / "net"                       # plain-XML versionado; *.net.xml gerado
PLAIN = REDE / "base"                       # prefixo: base.nod.xml, base.edg.xml, base.con.xml, base.tll.xml
REDE_BASE = REDE / "base.net.xml"
CORRIDAS = MODELO / "runs"                  # saídas das corridas (não versionadas)
SEGMENT_EDGE = RAIZ / "contracts" / "segment_edge.csv"

# Caixa do corredor denso (ARQUITETURA.md, M3): oeste, sul, este, norte.
CAIXA = (-8.661, 40.626, -8.639, 40.646)

SUMO_HOME = Path(sumo.SUMO_HOME)
os.environ["SUMO_HOME"] = str(SUMO_HOME)
BIN = SUMO_HOME / "bin"
TOOLS = SUMO_HOME / "tools"


def correr(args: list, **kw) -> subprocess.CompletedProcess:
    """Corre um binário ou ferramenta do SUMO; falha com a saída de erro à vista."""
    r = subprocess.run([str(a) for a in args], capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(str(args[0])).name} falhou:\n{r.stdout[-2000:]}\n{r.stderr[-4000:]}")
    return r


def binario(nome: str) -> Path:
    return BIN / f"{nome}.exe" if os.name == "nt" else BIN / nome


def ferramenta(nome: str) -> list:
    return [sys.executable, TOOLS / nome]
