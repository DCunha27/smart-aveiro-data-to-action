import duckdb, sys, csv, json, math
D=sys.argv[1]; c=duckdb.connect(); c.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4")
def q(t,s):
    print('##',t)
    for r in c.sql(s).fetchall(): print('  ',r)
def num(k): return f"cast(coalesce(json_extract_string(documentJson,'$.{k}.\"$numberDouble\"'),json_extract_string(documentJson,'$.{k}.\"$numberInt\"'),json_extract_string(documentJson,'$.{k}')) as double)"
csv.field_size_limit(10**9); rows=[]
for r in csv.DictReader(open(f'{D}/reference-entities/RoadSegment.csv')):
    rows.append((r['entityId'],r['name'],float(json.loads(r['maxAllowedVelocity'])[0])))
c.execute("create table ref(entityId varchar,name varchar,vmax double)"); c.executemany("insert into ref values (?,?,?)",rows)
c.execute(f"""create table rs as select entityId, json_extract_string(documentJson,'$.sensorType') sensor, json_extract_string(documentJson,'$.observedBy') obs, {num('directionLane')} dir, {num('averageVelocity')} v,
 to_timestamp(cast(json_extract_string(eventTimestamp,'$."$date"."$numberLong"') as bigint)/1000) ts from read_csv('{D}/roadsegments_stats.csv', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)""")
q('paired camera/radar median speed ratio per segment (segments with >=200 each)', "select count(*) n, quantile_cont(r,[0.1,0.25,0.5,0.75,0.9]), sum((r between 0.6 and 1.6)::int) near1, sum((r between 2.5 and 4.5)::int) near36 from (select entityId, median(case when sensor='Camera' then v end)/median(case when sensor='Radar' then v end) r from rs where v>0 group by 1 having sum((sensor='Camera')::int)>=200 and sum((sensor='Radar')::int)>=200)")
c.execute("create table a as select rs.* from rs join ref using(entityId) where name='Avenida 25 de Abril' and vmax between 8.3 and 8.4 and v>0 and sensor<>'V2X'")
q('25A segs limit30: per seg sensor counts', "select right(entityId,5), sum((sensor='Radar')::int), sum((sensor='Camera')::int), count(distinct obs) from a group by 1 order by 2 desc")
c.execute("create table src as select entityId, case when sum((sensor='Radar')::int)>=500 then 'Radar' else 'Camera' end s from a group by 1")
c.execute("create table b as select a.*, case when hour(ts)<6 then '00-06' when hour(ts)<10 then '06-10' when hour(ts)<16 then '10-16' when hour(ts)<20 then '16-20' else '20-24' end p from a join src using(entityId) where sensor=s")
q('V single source limit30: total', "select count(*), round(100*avg((v>8.333)::int),1), round(100*avg((v>10.833)::int),1), round(quantile_cont(v,0.85)*3.6) from b")
q('V single source by period', "select p, count(*), round(100*avg((v>8.333)::int),1), round(100*avg((v>10.833)::int),1), round(quantile_cont(v,0.85)*3.6) from b group by 1 order by 1")
q('V radar only by period', "select case when hour(ts)<6 then '00-06' when hour(ts)<20 then '06-20' else '20-24' end p, count(*), round(100*avg((v>8.333)::int),1), round(100*avg((v>10.833)::int),1), round(quantile_cont(v,0.85)*3.6) from a where sensor='Radar' group by 1 order by 1")
q('V camera only by period', "select case when hour(ts)<6 then '00-06' when hour(ts)<20 then '06-20' else '20-24' end p, count(*), round(100*avg((v>8.333)::int),1), round(100*avg((v>10.833)::int),1) from a where sensor='Camera' group by 1 order by 1")
q('night weekday vs weekend', "select dayofweek(ts) in (0,6) wk, count(*), round(100*avg((v>10.833)::int),1) from b where p='00-06' group by 1")
q('daily night pct>39 (single source)', "select list(round(x,1) order by d), round(avg(x),1), round(stddev(x),1) from (select cast(ts as date) d, 100*avg((v>10.833)::int) x from b where p='00-06' group by 1 having count(*)>300)")
q('daily all-day pct>30', "select list(round(x,1) order by d), round(avg(x),1), round(stddev(x),1) from (select cast(ts as date) d, 100*avg((v>8.333)::int) x from b group by 1 having count(*)>5000)")
c.execute("drop table rs")
num2="cast(coalesce(json_extract_string(documentJson,'$.wait_time.\"$numberDouble\"'),json_extract_string(documentJson,'$.wait_time.\"$numberInt\"'),json_extract_string(documentJson,'$.wait_time')) as double)"
c.execute(f"""create table w as select right(entityId,4) id, {num2} w, to_timestamp(cast(json_extract_string(eventTimestamp,'$."$date"."$numberLong"') as bigint)/1000) ts from read_csv('{D}/smartcrosswalk.csv', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000) where right(entityId,4) in ('0011','0012')""")
q('junction daily: n measured, n>30, pct', "select list(n order by d), list(k order by d), list(round(100.0*k/n,1) order by d), round(avg(100.0*k/n),1), round(stddev(100.0*k/n),1) from (select cast(ts as date) d, sum((w is not null)::int) n, sum((w>30)::int) k from w group by 1 having count(*)>1500)")
q('junction totals', "select count(*), sum((w is not null)::int), sum((w>30)::int), round(avg(case when w>30 then w end)) from w")
