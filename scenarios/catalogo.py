"""M4 — catálogo de alterações: liga cada tipo de alteração ao caso, à medida e ao código do RST."""
from __future__ import annotations

import functools
from pathlib import Path

import yaml

CATALOGO = Path(__file__).with_name("catalogo.yaml")
POR_CONFERIR = "a conferir no texto legal (dono: D)"


@functools.lru_cache(maxsize=1)
def carregar() -> dict:
    return yaml.safe_load(CATALOGO.read_text(encoding="utf-8"))["alteracoes"]


def do_caso(caso: str) -> dict | None:
    """A entrada do catálogo que serve um caso (P, V ou C); None para o caso E, que não altera nada."""
    return next((dict(v, tipo=k) for k, v in carregar().items() if v["caso"] == caso), None)


def texto_rst(entrada: dict) -> str:
    """Frase da ficha: o código, se já foi conferido; senão diz que está por conferir."""
    if entrada.get("rst"):
        return f"{entrada['sinais']}: {entrada['rst']} (conferido em {entrada.get('rst_conferido_em') or 'data por registar'})"
    return f"{entrada['sinais']}; códigos do RST {POR_CONFERIR}"
