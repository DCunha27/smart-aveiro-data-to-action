"""Monitor de piloto: compara dois períodos nos mesmos sensores e diz "mexeu" ou "não mexeu".

Serve o GET /pilot/{caso}?antes=…&depois=… e as duas provas da demo:
placebo (duas metades da semana, sem intervenção) e efeito injetado.

Uso:
    python -m diagnose.piloto
"""
from __future__ import annotations

import math

from ingest.common import V39

from .casos import CRUZAMENTO_P, RUA_V, Z_MDE, em_lista
from .ranking import CRUZAMENTOS, ESPERA_MUITO_LONGA_S, abrir

Z_DECISAO = 1.96            # 5% bilateral
INDICADORES = {
    # caso: (nome, tabela e filtro, condição de excedência)
    "P": ("pct_esperas_maior_45s",
          f"crosswalk_waits where passadeira in {em_lista(CRUZAMENTOS[CRUZAMENTO_P])} and espera is not null",
          f"espera > {ESPERA_MUITO_LONGA_S}"),
    "V": ("pct_acima_39kmh_madrugada_radar",
          f"""crossings x join ref_segments r using (segmento) where r.nome = '{RUA_V}'
              and r.vmax_ms between 8.3 and 8.4 and x.sensor = 'Radar' and x.velocidade is not null and hour(x.ts) < 6""",
          f"velocidade > {V39}"),
}


def contar(c, caso: str, periodo: tuple[str, str]) -> tuple[int, int]:
    """(n, excedências) do indicador no período [início, fim[ em UTC."""
    _, de, cond = INDICADORES[caso]
    return c.execute(f"""select count(*), coalesce(sum(({cond})::int), 0) from {de}
                         and ts >= cast('{periodo[0]}' as timestamptz)
                         and ts < cast('{periodo[1]}' as timestamptz)""").fetchone()


def monitor(caso: str, antes: tuple[str, str], depois: tuple[str, str], injetar_pontos: float | None = None) -> dict:
    """Compara o indicador do caso entre dois períodos.

    injetar_pontos: baixa artificialmente o indicador do período "depois" nesse número de
    pontos percentuais (prova de que o monitor dispara); "mde" injeta o efeito mínimo detetável.
    """
    c = abrir()
    (n0, k0), (n1, k1) = contar(c, caso, antes), contar(c, caso, depois)
    if not n0 or not n1:
        return {"caso": caso, "indicador": INDICADORES[caso][0], "veredicto": "sem_dados",
                "antes": {"n": n0}, "depois": {"n": n1}}
    p0 = k0 / n0
    ep = 100 * math.sqrt(p0 * (1 - p0) * (1 / n0 + 1 / n1))   # erro binomial da diferença, em pontos
    mde = Z_MDE * ep
    if injetar_pontos == "mde":
        injetar_pontos = mde
    if injetar_pontos:
        k1 = max(k1 - round(injetar_pontos / 100 * n1), 0)
    dif = 100 * (k1 / n1 - p0)
    return {
        "caso": caso, "indicador": INDICADORES[caso][0], "unidade": "%",
        "antes": {"periodo": list(antes), "n": n0, "valor": round(100 * p0, 2)},
        "depois": {"periodo": list(depois), "n": n1, "valor": round(100 * k1 / n1, 2)},
        "diferenca_pontos": round(dif, 2), "erro_padrao_pontos": round(ep, 2),
        "limiar_pontos": round(Z_DECISAO * ep, 2), "efeito_minimo_detetavel_pontos": round(mde, 2),
        "efeito_injetado_pontos": round(injetar_pontos, 2) if injetar_pontos else None,
        "veredicto": "mexeu" if abs(dif) > Z_DECISAO * ep else "nao_mexeu",
    }


# As duas metades da semana de dados (partida em 7 nov), sem qualquer intervenção.
METADE_1 = ("2026-11-03", "2026-11-07")
METADE_2 = ("2026-11-07", "2026-11-11")


def provas() -> dict:
    return {
        "P_placebo": monitor("P", METADE_1, METADE_2),
        "P_efeito_injetado": monitor("P", METADE_1, METADE_2, injetar_pontos="mde"),
        "V_placebo": monitor("V", METADE_1, METADE_2),
    }


def main() -> None:
    import json

    from ingest.common import RAIZ
    pr = provas()
    (RAIZ / "results" / "piloto_provas.json").write_text(json.dumps(pr, indent=2, ensure_ascii=False), encoding="utf-8")
    for nome, m in pr.items():
        print(f"{nome}: {m['antes']['valor']}% (n={m['antes']['n']}) -> {m['depois']['valor']}% (n={m['depois']['n']}); "
              f"diferença {m['diferenca_pontos']} pontos, limiar {m['limiar_pontos']}"
              + (f", injetado {m['efeito_injetado_pontos']}" if m["efeito_injetado_pontos"] else "")
              + f" => {m['veredicto'].upper()}")


if __name__ == "__main__":
    main()
