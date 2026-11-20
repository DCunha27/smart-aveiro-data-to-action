"""M2 — Diagnóstico e ranking, só com dados (lê o Parquet do M1).

Ordena todas as passadeiras por peões por dia com espera longa, todos os troços de
limite 30 por passagens acima do limite e todos os parques por ocupação de pico.
Cada linha sai com n, banda, nulos, fonte e proveniência.

Uso:
    python -m diagnose.ranking        # escreve results/diagnosis.json
"""
from __future__ import annotations

import json
import math

from ingest.common import DERIVED, PARQUET, RAIZ, V30, V39, ligar, p

ESPERA_LONGA_S = 30
ESPERA_MUITO_LONGA_S = 45
LIMITE_30 = "r.vmax_ms between 8.3 and 8.4"
PICO_MAXIMO = 0.85
# Passadeiras que são o mesmo cruzamento (FACTOS_DOS_DADOS.md, terceira passagem).
CRUZAMENTOS = {"Av. de Araújo e Silva × Av. Artur Ravara": ("0011", "0012")}


def abrir():
    c = ligar()
    for t in ("ref_segments", "crossings", "edge_flows", "crosswalk_waits", "parking_stays"):
        c.execute(f"create view {t} as select * from '{p(PARQUET / (t + '.parquet'))}'")
    for t in ("segment_source", "crosswalk_summary", "parking_spots"):
        c.execute(f"create view {t} as select * from '{p(DERIVED / (t + '.parquet'))}'")
    return c


def linhas(c, sql: str) -> list[dict]:
    cur = c.execute(sql)
    nomes = [d[0] for d in cur.description]
    return [dict(zip(nomes, r)) for r in cur.fetchall()]


# ---------------------------------------------------------------- passadeiras
def esperas(c, onde: str = "true") -> dict:
    """Contagens de espera para um conjunto de passadeiras (cláusula sobre `passadeira`)."""
    r = linhas(c, f"""
        with w as (select * from crosswalk_waits where {onde}),
        lim as (select cast(min(ts) as date) d0, cast(max(ts) as date) d1,
                       epoch(max(ts) - min(ts)) / 86400.0 dias from crosswalk_waits),
        dia as (select cast(ts as date) d, 100.0 * sum((espera > {ESPERA_LONGA_S})::int) / count(espera) pct
                from w, lim where cast(ts as date) > d0 and cast(ts as date) < d1
                group by 1 having count(espera) >= 50)
        select count(*) n, count(espera) medidas, sum((espera > {ESPERA_LONGA_S})::int) acima_30,
               sum((espera > {ESPERA_MUITO_LONGA_S})::int) acima_45,
               sum(travessia_rejeitada::int) rejeitadas, sum(espera) / 3600 horas_espera,
               (select round(dias) from lim) dias,
               (select min(pct) from dia) dia_min, (select max(pct) from dia) dia_max,
               (select count(*) from dia) dias_completos
        from w""")[0]
    m = r["medidas"] or 0
    por_dia = (r["acima_30"] or 0) / r["dias"]
    return {
        "n": r["n"], "medidas": m, "acima_30s": r["acima_30"] or 0, "acima_45s": r["acima_45"] or 0,
        "nulos_pct": round(100 * (r["n"] - m) / r["n"], 1) if r["n"] else None,
        "pct_acima_30s": round(100 * (r["acima_30"] or 0) / m, 1) if m else None,
        "pct_acima_45s": round(100 * (r["acima_45"] or 0) / m, 1) if m else None,
        "horas_espera": round(r["horas_espera"] or 0, 1),
        "peoes_dia_acima_30s": round(por_dia, 1),
        # limite inferior: só os medidos; superior: os não medidos esperam como os medidos
        "banda": [round(por_dia, 1), round(por_dia * r["n"] / m, 1)] if m else None,
        "banda_dias_pct_acima_30s": [round(r["dia_min"], 1), round(r["dia_max"], 1)] if r["dias_completos"] else None,
        "dias_completos": r["dias_completos"], "travessia_rejeitada": r["rejeitadas"],
    }


def ranking_passadeiras(c) -> list[dict]:
    saida = []
    resumo = linhas(c, "select * from crosswalk_summary")
    grupos = [(f"Passadeira {s['passadeira']} — {s['rua']}", (s["passadeira"],), "passadeira", s) for s in resumo]
    grupos += [(nome, ids, "cruzamento", None) for nome, ids in CRUZAMENTOS.items()]
    onde_esta = {s["passadeira"]: (s["lon"], s["lat"]) for s in resumo}
    for local, ids, tipo, s in grupos:
        e = esperas(c, "passadeira in (" + ",".join(f"'{i}'" for i in ids) + ")")
        pts = [onde_esta[i] for i in ids if onde_esta.get(i, (None,))[0] is not None]
        e["coordenadas"] = [sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)] if pts else None
        avisos = []
        if s and not s["suficiente"]:
            avisos.append(f"só {s['dias_com_dados']} dias com dados (mínimo 5): fora do ranking")
        saida.append({
            "local": local, "tipo": tipo, "passadeiras": list(ids),
            "indicador": "peoes_dia_espera_maior_30s", "unidade": "peões/dia",
            "valor": e["peoes_dia_acima_30s"], "n": e["medidas"], "banda": e["banda"],
            "nulos": e["nulos_pct"], "fonte": "camara", "proveniencia": "medido",
            "detalhe": e, "avisos": avisos, "no_ranking": not avisos,
        })
    return ordenar(saida)


# ---------------------------------------------------------------- velocidade
def velocidade(c, onde: str, por: str | None = None) -> list[dict]:
    """KPI de velocidade em troços de limite 30, uma fonte por troço (radar, senão câmara)."""
    chave = f"{por}," if por else ""
    grupo = "group by 1" if por else ""
    return linhas(c, f"""
        with b as (select x.*, r.nome, x.sensor fonte, cast(x.ts as date) d, hour(x.ts) < 6 madrugada
                   from crossings x join ref_segments r using (segmento)
                   join (select distinct segmento, sensor from segment_source) s
                     on s.segmento = x.segmento and s.sensor = x.sensor
                   where {LIMITE_30} and x.velocidade is not null and ({onde})),
        lim as (select cast(min(ts) as date) d0, cast(max(ts) as date) d1,
                       round(epoch(max(ts) - min(ts)) / 86400.0) dias from crossings)
        select {chave} count(*) n, sum(n_linhas) n_com_duplicados, count(distinct segmento) trocos,
               sum((velocidade > {V30})::int) acima_30, sum((velocidade > {V39})::int) acima_39,
               round(100.0 * avg((velocidade > {V30})::int), 1) pct_acima_30,
               round(100.0 * avg((velocidade > {V39})::int), 1) pct_acima_39,
               round(quantile_cont(velocidade, 0.85) * 3.6) v85_kmh,
               sum(madrugada::int) n_madrugada,
               round(100.0 * sum((madrugada and velocidade > {V30})::int) / nullif(sum(madrugada::int), 0), 1) pct_acima_30_madrugada,
               round(100.0 * sum((madrugada and velocidade > {V39})::int) / nullif(sum(madrugada::int), 0), 1) pct_acima_39_madrugada,
               round(sum((madrugada and velocidade > {V39})::int) / any_value(dias)) acima_39_por_noite,
               round(sum((velocidade > {V30})::int) / any_value(dias)) acima_30_por_dia,
               any_value(dias) dias,
               sum((fonte = 'Radar')::int) n_radar, count(distinct case when fonte = 'Radar' then segmento end) trocos_radar,
               any_value(nome) nome
        from b, lim {grupo}""")


def banda_dias_velocidade(c, onde: str) -> list[float] | None:
    r = c.execute(f"""
        with lim as (select cast(min(ts) as date) d0, cast(max(ts) as date) d1 from crossings)
        select min(pct), max(pct), count(*) from (
            select 100.0 * avg((x.velocidade > {V30})::int) pct
            from crossings x join ref_segments r using (segmento)
            join (select distinct segmento, sensor from segment_source) s
              on s.segmento = x.segmento and s.sensor = x.sensor, lim
            where {LIMITE_30} and x.velocidade is not null and ({onde})
              and cast(x.ts as date) > d0 and cast(x.ts as date) < d1
            group by cast(x.ts as date) having count(*) >= 100)""").fetchone()
    return [round(r[0], 1), round(r[1], 1)] if r[2] else None


def linha_velocidade(c, k: dict, local: str, tipo: str, onde: str) -> dict:
    fonte = "radar" if k["trocos_radar"] == k["trocos"] else "camara" if k["trocos_radar"] == 0 else "radar+camara"
    return {
        "local": local, "tipo": tipo,
        "indicador": "passagens_dia_acima_30kmh", "unidade": "passagens/dia",
        "valor": k["acima_30_por_dia"], "n": k["n"], "banda": banda_dias_velocidade(c, onde),
        "banda_unidade": "% acima de 30 km/h, mínimo e máximo entre dias completos",
        "nulos": 0.0, "fonte": fonte, "proveniencia": "medido",
        "detalhe": {x: k[x] for x in k if x != "nome"},
        "avisos": [] if k["n"] >= 1000 else ["menos de 1 000 travessias"], "no_ranking": k["n"] >= 1000,
    }


def ranking_velocidade(c) -> list[dict]:
    saida = []
    for k in velocidade(c, "true", por="segmento"):
        seg = k.pop("segmento")
        saida.append(linha_velocidade(c, k, f"{k['nome']} — troço {seg[-5:]}", "troco_30", f"x.segmento = '{seg}'")
                     | {"segmento": seg})
    for k in velocidade(c, "true", por="nome"):
        nome = k["nome"]
        saida.append(linha_velocidade(c, k, nome, "rua_30", "r.nome = '" + nome.replace("'", "''") + "'"))
    return ordenar([s for s in saida if s["tipo"] == "rua_30"]) + ordenar([s for s in saida if s["tipo"] == "troco_30"])


# ---------------------------------------------------------------- estacionamento
def ocupacao(c) -> list[dict]:
    """Pico de ocupação por dispositivo: mínimo e máximo sobre as 9 afinações de debouncing."""
    return linhas(c, """
        with lim as (select cast(min(t0) as date) + 1 d0, cast(max(t1) as date) d1 from parking_stays),
        hrs as (select unnest(generate_series(cast(d0 as timestamptz) + interval '30 minutes',
                              cast(d1 as timestamptz) - interval '30 minutes', interval '1 hour')) h from lim),
        o as (select fusao_s, minimo_min, dispositivo, h, count(distinct lugar) occ
              from parking_stays join hrs on t0 <= h and t1 > h group by all),
        cap as (select dispositivo, count(*) lugares, avg(lon) lon, avg(lat) lat from parking_spots group by 1),
        pico as (select fusao_s, minimo_min, dispositivo, max(occ) pico from o group by all)
        select dispositivo, lugares, count(*) afinacoes, min(pico) pico_min_lugares, max(pico) pico_max_lugares,
               round(100.0 * min(pico) / lugares) pico_min_pct, round(100.0 * max(pico) / lugares) pico_max_pct,
               [any_value(lon), any_value(lat)] coordenadas
        from pico join cap using (dispositivo) group by 1, 2 order by 1""")


def ranking_parques(c) -> list[dict]:
    saida = []
    for o in ocupacao(c):
        necessarios = math.ceil(o["pico_max_lugares"] / PICO_MAXIMO)
        o["lugares_acima_da_necessidade"] = max(o["lugares"] - necessarios, 0)
        saida.append({
            "local": f"Parque do dispositivo {o['dispositivo']}", "tipo": "parque",
            "indicador": "ocupacao_de_pico", "unidade": "%",
            "valor": o["pico_max_pct"], "n": o["lugares"], "banda": [o["pico_min_pct"], o["pico_max_pct"]],
            "banda_unidade": "pico mínimo e máximo nas 9 afinações de debouncing",
            "nulos": None, "fonte": "sensor_de_lugar", "proveniencia": "medido",
            "detalhe": o, "no_ranking": True,
            "avisos": ["ocupação é um mínimo provável: o ruído do sensor parte estadias longas",
                       "lugares sem eventos: estado desconhecido"],
        })
    return ordenar(saida)


def ordenar(ls: list[dict]) -> list[dict]:
    ls.sort(key=lambda x: (not x["no_ranking"], -(x["valor"] or 0)))
    pos = 0
    for x in ls:
        pos += x["no_ranking"]
        x["posicao"] = pos if x["no_ranking"] else None
    return ls


DENSO = 1000    # observações da fonte para um segmento contar como medido


def rede(c=None) -> dict:
    """GeoJSON dos segmentos com cobertura (medido | sem_dados; calibrado só depois do SUMO)."""
    ls = (c or abrir()).execute("""
        select r.segmento, r.nome, r.geometria, round(r.vmax_ms * 3.6) limite_kmh, r.oneway,
               coalesce(s.n, 0) n, s.sensor
        from ref_segments r left join (select segmento, any_value(sensor) sensor, sum(n) n
                                       from segment_source group by 1) s using (segmento)""").fetchall()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": {"type": "LineString", "coordinates": json.loads(g)},
         "properties": {"segmento": seg, "nome": nome, "limite_kmh": lim, "oneway": ow, "observacoes": n,
                        "fonte": {"Radar": "radar", "Camera": "camara"}.get(sensor),
                        "cobertura": "medido" if n >= DENSO else "sem_dados"}}
        for seg, nome, g, lim, ow, n, sensor in ls]}


def diagnostico() -> dict:
    c = abrir()
    ini, fim = c.execute("select min(ts), max(ts) from crossings").fetchone()
    return {
        "periodo": {"inicio": str(ini), "fim": str(fim)},
        "glossario": {"medido": "contado diretamente nos sensores", "calibrado": "ajustado a medições",
                      "simulado": "saída de modelo", "pressuposto": "valor assumido, por confirmar"},
        "passadeiras": ranking_passadeiras(c),
        "velocidade": ranking_velocidade(c),
        "parques": ranking_parques(c),
    }


def main() -> None:
    d = diagnostico()
    destino = RAIZ / "results" / "diagnosis.json"
    destino.write_text(json.dumps(d, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    (RAIZ / "results" / "network.json").write_text(json.dumps(rede(), ensure_ascii=False), encoding="utf-8")
    for titulo, chave in (("PASSADEIRAS (peões/dia com espera > 30 s)", "passadeiras"),
                          ("LIMITE 30 (passagens/dia acima de 30 km/h)", "velocidade"),
                          ("PARQUES (pico de ocupação, %)", "parques")):
        print(f"\n== {titulo}")
        for x in d[chave]:
            pos = f"{x['posicao']:>2}" if x["posicao"] else " -"
            print(f"{pos}  {x['valor']:>8}  n={x['n']:<7} banda={x['banda']}  [{x['tipo']}] {x['local']}"
                  + (f"  ! {x['avisos'][0]}" if x["avisos"] and x["tipo"] != "parque" else ""))
    print(f"\nEscrito: {destino}")


if __name__ == "__main__":
    main()
