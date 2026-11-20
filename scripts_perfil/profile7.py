import duckdb, sys, csv, json
D=sys.argv[1]; c=duckdb.connect(); c.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4")
def q(t,s):
    print('##',t)
    for r in c.sql(s).fetchall(): print('  ',r)
def num(k): return f"cast(coalesce(json_extract_string(documentJson,'$.{k}.\"$numberDouble\"'),json_extract_string(documentJson,'$.{k}.\"$numberInt\"'),json_extract_string(documentJson,'$.{k}')) as double)"
csv.field_size_limit(10**9)
ids=[r['entityId'] for r in csv.DictReader(open(f'{D}/reference-entities/RoadSegment.csv')) if r['name']=='Avenida 25 de Abril']
c.execute("create table ids(entityId varchar)"); c.executemany("insert into ids values (?)",[(i,) for i in ids])
c.execute(f"""create table rs as select entityId, json_extract_string(documentJson,'$.sensorType') sensor, json_extract_string(documentJson,'$.vehicleCategory') cat, {num('directionLane')} dir, {num('averageVelocity')} v,
 to_timestamp(cast(json_extract_string(eventTimestamp,'$."$date"."$numberLong"') as bigint)/1000) ts from read_csv('{D}/roadsegments_stats.csv', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000) where entityId in (select entityId from ids)""")
q('segs', "select count(distinct entityId), count(*) from rs")
q('by hour block all days: n, %>30, %>39, v85', "select case when hour(ts)<6 then '00-06' when hour(ts)<10 then '06-10' when hour(ts)<16 then '10-16' when hour(ts)<20 then '16-20' else '20-24' end b, count(*) n, round(100*avg((v>8.333)::int),1), round(100*avg((v>10.833)::int),1), round(quantile_cont(v,0.85)*3.6) from rs where sensor<>'V2X' and v>0 group by 1 order by 1")
q('3h n', "select count(*) from rs where hour(ts)=3 and sensor<>'V2X' and v>0")
q('after cap partial: share >39 if speeds above 35 are capped... n/a; dir split and buses', "select dir, count(*) n, sum((cat='D')::int) buses, sum((cat='C')::int) trucks from rs group by 1")
q('per segment', "select right(entityId,5), count(*) n, round(100*avg((v>8.333)::int),1), sum((dir=0)::int), sum((dir=1)::int) from rs where sensor<>'V2X' group by 1 order by 2 desc")
q('weekday 17h and 8h veh/h top seg', "select hour(ts), round(count(*)/count(distinct cast(ts as date))) from rs where entityId=(select entityId from rs group by 1 order by count(*) desc limit 1) and dayofweek(ts) between 1 and 5 and hour(ts) in (8,17) group by 1")
