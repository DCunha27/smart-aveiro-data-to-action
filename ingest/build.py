"""M1 — Ingestão: CSV do ATCLL -> Parquet, em streaming com DuckDB.

Uso:
    python -m ingest.build [--raw data/raw] [--desde 2026-11-03] [--ate 2026-11-11]

Saídas em data/parquet/:
    ref_segments     1 segmento da rede de referência
    crossings        1 travessia de veículo (duplicados contados e removidos)
    edge_flows       segmento x sentido x 15 min (uma fonte por segmento; V2X fora)
    crosswalk_waits  1 travessia pedonal
    parking_stays    1 estadia, para as 9 afinações de debouncing
Saídas em data/derived/:
    segment_source, device_factors, crosswalk_summary, parking_spots,
    conservation, ingest_report.json
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from .common import DERIVED, PARQUET, RAW, filtro_datas, ler_csv, ligar, num, p, segmentos_referencia, ts, txt

RADAR_MINIMO = 500              # linhas de radar para o radar ser a fonte do segmento
PARTILHA_MINIMA = 200           # linhas de cada sensor para um troço contar como partilhado
FATOR_MIN, FATOR_MAX = 0.3, 3.0
FUSOES_S = (30, 60, 120)        # fundir intervalos livres até X s
MINIMOS_MIN = (2, 5, 10)        # descartar estadias abaixo de X min
TRAVESSIA_MINIMA_S = 2.0
DIAS_MINIMOS_PASSADEIRA = 5

# observedBy é uma lista de RoadSideUnit por segmento: fica "0003+0004"; vazia ou ausente -> NULL
DISPOSITIVO = (
    "nullif(regexp_replace(replace(cast(json_extract(documentJson,'$.observedBy') as varchar),"
    "'urn:ngsi-ld:RoadSideUnit:',''), '[\\[\\]\" ]', '', 'g'), '')"
)


def gravar(c, tabela: str, destino: Path) -> int:
    c.execute(f"copy {tabela} to '{p(destino)}' (format parquet, compression zstd)")
    return c.execute(f"select count(*) from {tabela}").fetchone()[0]


def referencia(c, raw: Path) -> None:
    c.execute(
        "create table ref_segments(segmento varchar, nome varchar, comprimento_m double, oneway boolean,"
        " vias double, vmax_ms double, lon0 double, lat0 double, lon1 double, lat1 double, geometria varchar)"
    )
    c.executemany("insert into ref_segments values (?,?,?,?,?,?,?,?,?,?,?)", segmentos_referencia(raw))


def travessias(c, raw: Path, onde: str, rel: dict) -> None:
    # Única passagem pelo CSV de 3,1 GiB. A replace() troca vírgulas da lista por '+'.
    c.execute(f"""create table bruto as select * from (
        select entityId segmento, {ts()} ts, cast({num('directionLane')} as integer) sentido,
               {txt('vehicleCategory')} categoria, {txt('sensorType')} sensor,
               replace({DISPOSITIVO}, ',', '+') dispositivo,
               {num('averageVelocity')} v, {num('duration')} duracao, {num('count')} contagem
        from {ler_csv(raw / 'roadsegments_stats.csv')}){onde}""")
    rel["roadsegments_linhas_brutas"] = c.execute("select count(*) from bruto").fetchone()[0]
    rel["count_diferente_de_1"] = c.execute("select count(*) from bruto where contagem is distinct from 1").fetchone()[0]
    # Chave: segmento, eventTimestamp, sentido, categoria, sensor, observedBy, velocidade.
    c.execute("""create table crossings as
        select segmento, ts, sentido, categoria, sensor, dispositivo,
               case when v > 0 then v end velocidade,
               any_value(duracao) duracao,
               coalesce(any_value(duracao) <= 0, true) duracao_invalida,
               count(*) n_linhas
        from bruto group by segmento, ts, sentido, categoria, sensor, dispositivo, v""")
    c.execute("drop table bruto")
    r = c.execute("""select count(*), sum(n_linhas), sum((velocidade is null)::int), sum(duracao_invalida::int),
                        count(distinct segmento), min(ts), max(ts) from crossings""").fetchone()
    rel.update(crossings_linhas=r[0], duplicados_removidos=r[1] - r[0], velocidade_nula=r[2],
               duracao_invalida=r[3], segmentos_com_dados=r[4], inicio=str(r[5]), fim=str(r[6]))
    rel["segmentos_1000_obs"] = c.execute(
        "select count(*) from (select segmento from crossings group by 1 having sum(n_linhas) >= 1000)").fetchone()[0]
    rel["linhas_por_sensor"] = dict(c.execute("select sensor, count(*) from crossings group by 1").fetchall())


def fontes_e_fatores(c, rel: dict) -> None:
    # Uma fonte por segmento: radar se tiver >= RADAR_MINIMO travessias com velocidade, senão câmara. V2X fora.
    c.execute(f"""create table fonte_seg as
        select segmento,
               case when sum((sensor='Radar' and velocidade is not null)::int) >= {RADAR_MINIMO}
                    then 'Radar' else 'Camera' end sensor
        from crossings where sensor <> 'V2X' group by 1""")
    c.execute("""create table segment_source as
        select x.segmento, x.sentido, x.sensor, any_value(x.dispositivo) dispositivo, count(*) n
        from crossings x join fonte_seg f on x.segmento = f.segmento and x.sensor = f.sensor
        group by 1, 2, 3""")
    # Fator de deteção: contagem da câmara ÷ contagem do radar nos troços partilhados, mediana por dispositivo.
    c.execute(f"""create table partilhados as
        select segmento, any_value(dispositivo) dispositivo,
               sum((sensor='Camera')::int) n_camara, sum((sensor='Radar')::int) n_radar,
               median(case when sensor='Camera' then velocidade end) v_camara,
               median(case when sensor='Radar' then velocidade end) v_radar
        from crossings where sensor <> 'V2X' group by 1
        having n_camara >= {PARTILHA_MINIMA} and n_radar >= {PARTILHA_MINIMA}""")
    c.execute(f"""create table device_factors as
        with disp as (select distinct sensor, dispositivo from crossings where sensor <> 'V2X'),
        cal as (select dispositivo, median(n_camara * 1.0 / n_radar) fator, count(*) trocos
                from partilhados group by 1),
        med as (select median(fator) m from cal where fator between {FATOR_MIN} and {FATOR_MAX})
        select d.sensor, d.dispositivo,
               case when d.sensor = 'Radar' then 1.0
                    when cal.fator is null then (select m from med)
                    when cal.fator between {FATOR_MIN} and {FATOR_MAX} then cal.fator end fator,
               case when d.sensor = 'Radar' then 'medido'
                    when cal.fator is null then 'pressuposto'
                    when cal.fator between {FATOR_MIN} and {FATOR_MAX} then 'calibrado'
                    else 'excluido' end fator_proveniencia,
               case when d.sensor = 'Camera' then cal.fator end razao_camara_radar,
               case when d.sensor = 'Camera' then coalesce(cal.trocos, 0) end trocos_partilhados
        from disp d left join cal on d.sensor = 'Camera' and cal.dispositivo is not distinct from d.dispositivo""")
    r = c.execute("""select count(*), median(n_camara*1.0/n_radar), median(v_camara/v_radar),
                        sum((v_camara/v_radar between 0.6 and 1.6)::int),
                        sum((v_camara/v_radar between 2.5 and 4.5)::int) from partilhados""").fetchone()
    rel["unidades"] = dict(trocos_partilhados=r[0], razao_contagens_mediana=round(r[1], 3),
                           razao_velocidades_mediana=round(r[2], 3), perto_de_1=r[3], perto_de_3_6=r[4])


def fluxos(c, rel: dict) -> None:
    # Grelha completa de janelas de 15 min, para distinguir "fluxo zero" de "sensor em baixo".
    c.execute("""create table janelas as select unnest(generate_series(
        (select time_bucket(interval '15 minutes', min(ts)) from crossings),
        (select max(ts) from crossings), interval '15 minutes')) janela""")
    c.execute("""create table cont as
        select x.segmento, x.sentido, time_bucket(interval '15 minutes', x.ts) janela, count(*) n
        from crossings x join segment_source s
          on x.segmento = s.segmento and x.sentido = s.sentido and x.sensor = s.sensor
        group by 1, 2, 3""")
    # Dispositivo vivo na janela = tem pelo menos uma linha em qualquer um dos seus segmentos.
    # Sem observedBy, o "dispositivo" é o próprio segmento.
    c.execute("""create table vivo as
        select distinct sensor, coalesce(dispositivo, 'seg:' || segmento) chave,
               time_bucket(interval '15 minutes', ts) janela
        from crossings where sensor <> 'V2X'""")
    c.execute("""create table edge_flows as
        select s.segmento, s.sentido sentido_corredor, cast(j.janela as date) dia, j.janela,
               coalesce(k.n, 0) n, s.sensor, s.dispositivo, f.fator, f.fator_proveniencia,
               v.janela is not null disponivel
        from segment_source s cross join janelas j
        left join cont k on k.segmento = s.segmento and k.sentido = s.sentido and k.janela = j.janela
        left join vivo v on v.sensor = s.sensor and v.janela = j.janela
                        and v.chave = coalesce(s.dispositivo, 'seg:' || s.segmento)
        left join device_factors f on f.sensor = s.sensor and f.dispositivo is not distinct from s.dispositivo""")
    r = c.execute("select count(*), sum(n), avg(disponivel::int) from edge_flows").fetchone()
    rel.update(edge_flows_linhas=r[0], edge_flows_travessias=int(r[1]), edge_flows_disponibilidade=round(r[2], 3))
    rel["travessias_da_fonte"] = c.execute("select sum(n) from segment_source").fetchone()[0]


def conservacao(c, rel: dict) -> None:
    # Troços consecutivos da mesma rua (partilham um extremo), ambos com >= 1000 travessias da fonte.
    c.execute("""create table conservation as
        with tot as (select segmento, any_value(sensor) sensor, sum(n) n from segment_source group by 1 having sum(n) >= 1000),
        pts as (select segmento, nome, round(lon0, 6) x, round(lat0, 6) y from ref_segments
                union all select segmento, nome, round(lon1, 6), round(lat1, 6) from ref_segments)
        select distinct a.segmento segmento_a, b.segmento segmento_b, a.nome, ta.n n_a, tb.n n_b,
               ta.sensor sensor_a, tb.sensor sensor_b,
               abs(ta.n - tb.n) * 1.0 / greatest(ta.n, tb.n) diferenca,
               case when (ta.sensor = 'Radar') <> (tb.sensor = 'Radar')
                    then case when ta.sensor = 'Radar' then a.segmento else b.segmento end
                    when ta.n >= tb.n then a.segmento else b.segmento end preferido
        from pts a join pts b on a.x = b.x and a.y = b.y and a.nome = b.nome and a.segmento < b.segmento
        join tot ta on ta.segmento = a.segmento join tot tb on tb.segmento = b.segmento""")
    r = c.execute("select count(*), sum((diferenca > 0.3)::int) from conservation").fetchone()
    rel["conservacao"] = dict(pares=r[0], pares_acima_de_30pct=r[1] or 0)


def passadeiras(c, raw: Path, onde: str, rel: dict) -> None:
    c.execute(f"""create table crosswalk_waits as select * from (
        select right(entityId, 4) passadeira, {ts()} ts, {num('wait_time')} espera, {num('traverse_time')} travessia,
               right({txt('from')}, 4) de, right({txt('to')}, 4) para, right({txt('observedBy')}, 4) dispositivo,
               coalesce({num('traverse_time')} < {TRAVESSIA_MINIMA_S}, false) travessia_rejeitada
        from {ler_csv(raw / 'smartcrosswalk.csv')}){onde}""")
    c.execute(f"""create table crosswalk_summary as
        select passadeira, any_value(r.roadName) rua,
               any_value(cast(json_extract(r.location, '$.coordinates[0][0][0]') as double)) lon,
               any_value(cast(json_extract(r.location, '$.coordinates[0][0][1]') as double)) lat,
               count(*) n, sum((espera is null)::int) nulos,
               round(100.0 * avg((espera is null)::int), 1) pct_nulos,
               sum(travessia_rejeitada::int) rejeitadas, count(distinct cast(ts as date)) dias_com_dados,
               count(distinct cast(ts as date)) >= {DIAS_MINIMOS_PASSADEIRA} suficiente
        from crosswalk_waits w
        left join {ler_csv(raw / 'reference-entities' / 'SmartCrosswalk.csv')} r on right(r.entityId, 4) = w.passadeira
        group by 1 order by 1""")
    r = c.execute("select count(*), count(distinct passadeira), sum((espera is null)::int) from crosswalk_waits").fetchone()
    rel["passadeiras"] = dict(linhas=r[0], passadeiras=r[1], espera_nula=r[2])


def estacionamento(c, raw: Path, onde: str, rel: dict) -> None:
    # recv (hora de chegada) desempata eventos do mesmo lugar no mesmo segundo: resultado determinístico.
    c.execute(f"""create table pk as select lugar, estado, dispositivo, epoch(ts) t, epoch(recv) recv, lon, lat from (
        select right(entityId, 4) lugar, {txt('status')} estado, right({txt('refDevice')}, 4) dispositivo, {ts()} ts,
               {ts('recvTime')} recv, {num('location.coordinates[0]')} lon, {num('location.coordinates[1]')} lat
        from {ler_csv(raw / 'smartparking.csv')}){onde}""")
    c.execute("""create table parking_spots as
        select lugar, any_value(dispositivo) dispositivo, count(*) n_eventos,
               any_value(lon) lon, any_value(lat) lat from pk group by 1""")
    # Intervalos ocupados reconstruídos a partir da sequência de eventos de cada lugar.
    c.execute("""create table iv as select * from (
        select lugar, dispositivo, estado, t t0, lead(t) over (partition by lugar order by t, recv, estado) t1 from pk)
        where estado = 'occupied' and t1 is not null""")
    partes = []
    for g in FUSOES_S:            # 1.º fundir intervalos livres curtos
        for m in MINIMOS_MIN:     # 2.º descartar estadias curtas
            partes.append(f"""
            select {g} fusao_s, {m} minimo_min, lugar, any_value(dispositivo) dispositivo,
                   to_timestamp(min(t0)) t0, to_timestamp(max(t1)) t1, max(t1) - min(t0) duracao_s
            from (select *, sum(novo) over (partition by lugar order by t0) grupo
                  from (select *, case when t0 - lag(t1) over (partition by lugar order by t0) <= {g}
                                       then 0 else 1 end novo from iv))
            group by lugar, grupo having max(t1) - min(t0) >= {m * 60}""")
    c.execute("create table parking_stays as " + " union all ".join(partes))
    r = c.execute("select count(*), count(distinct lugar), count(distinct dispositivo) from pk").fetchone()
    rel["estacionamento"] = dict(eventos=r[0], lugares=r[1], dispositivos=r[2],
                                 intervalos_ocupados=c.execute("select count(*) from iv").fetchone()[0])


def construir(raw: Path = RAW, desde: str | None = None, ate: str | None = None) -> dict:
    PARQUET.mkdir(parents=True, exist_ok=True)
    DERIVED.mkdir(parents=True, exist_ok=True)
    c = ligar()
    onde = filtro_datas(desde, ate)
    rel: dict = {"desde": desde, "ate": ate}
    t = time.time()
    referencia(c, raw)
    travessias(c, raw, onde, rel)
    fontes_e_fatores(c, rel)
    fluxos(c, rel)
    conservacao(c, rel)
    passadeiras(c, raw, onde, rel)
    estacionamento(c, raw, onde, rel)
    for tab in ("ref_segments", "crossings", "edge_flows", "crosswalk_waits", "parking_stays"):
        rel[f"parquet_{tab}"] = gravar(c, tab, PARQUET / f"{tab}.parquet")
    for tab in ("segment_source", "device_factors", "crosswalk_summary", "parking_spots", "conservation"):
        gravar(c, tab, DERIVED / f"{tab}.parquet")
    rel["segundos"] = round(time.time() - t)
    (DERIVED / "ingest_report.json").write_text(json.dumps(rel, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return rel


def main() -> None:
    a = argparse.ArgumentParser(description="M1: CSV do ATCLL -> Parquet")
    a.add_argument("--raw", type=Path, default=RAW)
    a.add_argument("--desde", help="início (UTC), ex. 2026-11-03")
    a.add_argument("--ate", help="fim exclusivo (UTC), ex. 2026-11-11")
    x = a.parse_args()
    print(json.dumps(construir(x.raw, x.desde, x.ate), indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
