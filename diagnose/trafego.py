"""Trânsito por hora do dia, para o painel central da interface. Só dados medidos.

Por troço com sensor (fonte única, dias úteis): veículos por hora e velocidade média em cada
hora do dia. O estado de cada troço compara a velocidade dessa hora com a melhor hora do
próprio troço (a sua velocidade livre), por isso não depende do limite da via.

Uso:
    python -m diagnose.trafego      # escreve results/trafego_horas.json
"""
from __future__ import annotations

import json

from ingest.common import RAIZ

from .casos import CRUZAMENTO_P, ESPERA_MINIMA_S, em_lista
from .ranking import CRUZAMENTOS, DENSO, ESPERA_LONGA_S, abrir

FLUIDO, MODERADO = 0.85, 0.65        # razão velocidade da hora ÷ velocidade livre do troço
MINIMO_POR_HORA = 20                 # travessias na semana para a hora de um troço contar
FATOR_PROPOSTA = 0.5                 # proposta do caso P mostrada no painel


def estado(razao: float | None) -> str:
    if razao is None:
        return "sem_dados"
    return "fluido" if razao >= FLUIDO else "moderado" if razao >= MODERADO else "congestionado"


def trafego_por_hora() -> dict:
    c = abrir()
    # Dias úteis que têm cada hora do dia (a semana começa e acaba a meio do dia).
    dias = dict(c.execute("""select hour(ts), count(distinct cast(ts as date)) from crossings
                             where dayofweek(ts) between 1 and 5 group by 1""").fetchall())
    linhas = c.execute(f"""
        select x.segmento, any_value(r.nome), hour(x.ts) h, count(*) n, avg(x.velocidade) * 3.6 v
        from crossings x join ref_segments r using (segmento)
        join (select segmento, any_value(sensor) sensor from segment_source group by 1 having sum(n) >= {DENSO}) s
          on s.segmento = x.segmento and s.sensor = x.sensor
        where x.velocidade is not null and dayofweek(x.ts) between 1 and 5
        group by 1, 3 order by 1, 3""").fetchall()
    segmentos: dict[str, dict] = {}
    for seg, nome, h, n, v in linhas:
        s = segmentos.setdefault(seg, {"segmento": seg, "nome": nome, "veic_h": [0] * 24, "kmh": [None] * 24, "n": [0] * 24})
        s["veic_h"][h], s["n"][h] = round(n / dias[h]), n
        s["kmh"][h] = round(v, 1) if n >= MINIMO_POR_HORA else None
    for s in segmentos.values():
        validas = [v for v in s["kmh"] if v is not None]
        s["livre_kmh"] = max(validas) if validas else None
        s["estado"] = [estado(v / s["livre_kmh"] if v is not None and s["livre_kmh"] else None) for v in s["kmh"]]
        del s["n"]

    horas = []
    for h in range(24):
        com = [s for s in segmentos.values() if s["kmh"][h] is not None]
        fluxo = sum(s["veic_h"][h] for s in segmentos.values())
        peso = sum(s["veic_h"][h] for s in com) or 1
        horas.append({
            "hora": h, "veic_h": fluxo,
            "kmh": round(sum(s["kmh"][h] * s["veic_h"][h] for s in com) / peso, 1) if com else None,
            "pct_congestionado": round(100 * sum(s["estado"][h] == "congestionado" for s in com) / len(com), 1) if com else None,
            "trocos_com_dados": len(com),
        })

    # Peões à espera mais de 30 s no cruzamento do caso P, por hora do dia: hoje e com a proposta.
    ids = em_lista(CRUZAMENTOS[CRUZAMENTO_P])
    peoes = {h: (a, b) for h, a, b in c.execute(f"""
        with lim as (select round(epoch(max(ts) - min(ts)) / 86400.0) dias from crosswalk_waits)
        select hour(ts), sum((espera > {ESPERA_LONGA_S})::int) / any_value(dias),
               sum(((case when espera > {ESPERA_MINIMA_S} then espera * {FATOR_PROPOSTA} else espera end) > {ESPERA_LONGA_S})::int) / any_value(dias)
        from crosswalk_waits, lim where passadeira in {ids} and espera is not null group by 1""").fetchall()}
    for x in horas:
        a, b = peoes.get(x["hora"], (0, 0))
        x["peoes_espera"], x["peoes_espera_proposta"] = round(a, 1), round(b, 1)

    return {
        "definicao": {"fluido": f"velocidade ≥ {FLUIDO:.0%} da velocidade livre do troço",
                      "moderado": f"entre {MODERADO:.0%} e {FLUIDO:.0%}", "congestionado": f"abaixo de {MODERADO:.0%}",
                      "velocidade_livre": "a hora do dia mais rápida de cada troço",
                      "base": "dias úteis, uma fonte por troço (radar, senão câmara)"},
        "fator_proposta": FATOR_PROPOSTA, "horas": horas, "segmentos": list(segmentos.values()),
    }


def main() -> None:
    d = trafego_por_hora()
    (RAIZ / "results" / "trafego_horas.json").write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print(f"{len(d['segmentos'])} troços")
    for x in d["horas"]:
        print(f"  {x['hora']:02d}h  {x['veic_h']:>6} veíc/h  {x['kmh']} km/h  {x['pct_congestionado']}% congestionado  "
              f"peões {x['peoes_espera']} -> {x['peoes_espera_proposta']}")


if __name__ == "__main__":
    main()
