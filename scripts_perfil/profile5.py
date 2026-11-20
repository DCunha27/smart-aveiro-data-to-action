import duckdb, sys, csv, json, math
D=sys.argv[1]
c=duckdb.connect(); c.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4")
def q(t,s):
    print('##',t)
    for r in c.sql(s).fetchall(): print('  ',r)
def num(col,k): return f"cast(coalesce(json_extract_string({col},'$.{k}.\"$numberDouble\"'),json_extract_string({col},'$.{k}.\"$numberInt\"'),json_extract_string({col},'$.{k}')) as double)"
def ts(col): return f"to_timestamp(cast(json_extract_string({col},'$.\"$date\".\"$numberLong\"') as bigint)/1000)"
def rd(f): return f"read_csv('{D}/{f}', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)"
csv.field_size_limit(10**9); rows=[]
for r in csv.DictReader(open(f'{D}/reference-entities/RoadSegment.csv')):
    rows.append((r['entityId'],r['name'],float(json.loads(r['maxAllowedVelocity'])[0])))
c.execute("create table ref(entityId varchar,name varchar,vmax double)"); c.executemany("insert into ref values (?,?,?)",rows)
c.execute(f"""create table rs as select entityId, json_extract_string(documentJson,'$.sensorType') sensor, json_extract_string(documentJson,'$.observedBy') obs, {num('documentJson','averageVelocity')} v, {num('documentJson','maxVelocity')} vx, {ts('eventTimestamp')} ts from {rd('roadsegments_stats.csv')}""")
q('reported speed, 30 km/h segments (vmax<8.4), non-V2X, by street', "select name, count(*) n, round(median(v)*3.6) med_kmh, round(quantile_cont(v,0.85)*3.6) v85_kmh, round(100*avg((v>8.333)::int),1) pct_over30, round(100*avg((v>8.333*1.3)::int),1) pct_over39 from rs join ref using(entityId) where vmax<8.4 and sensor<>'V2X' and v>0 group by 1 having n>3000 order by n desc")
q('reported speed, 50 km/h segments', "select name, count(*) n, round(quantile_cont(v,0.85)*3.6) v85, round(100*avg((v>13.889)::int),1) pct_over50 from rs join ref using(entityId) where vmax>13 and vmax<14 and sensor<>'V2X' and v>0 group by 1 having n>20000 order by pct_over50 desc limit 6")
q('camera median speed per device (unit test por dispositivo)', "select obs, count(*) n, round(median(v),1) from rs where sensor='Camera' group by 1 having n>5000 order by 3")
q('25 Abril hourly v85 weekday', "select hour(ts) h, count(*), round(quantile_cont(v,0.85)*3.6) from rs join ref using(entityId) where name='Avenida 25 de Abril' and sensor<>'V2X' and v>0 and hour(ts) in (3,8,13,17,22) group by 1 order by 1")
c.execute("drop table rs")
# crosswalk availability per day
c.execute(f"create table w as select right(entityId,4) id, {ts('eventTimestamp')} ts from {rd('smartcrosswalk.csv')}")
q('cw rows per day', "select id, list(n order by d) from (select id, cast(ts as date) d, count(*) n from w where id in ('0011','0012','0009','0019') group by 1,2) group by 1")
# parking: rebuild intervals from events
c.execute(f"create table pk as select entityId sp, json_extract_string(documentJson,'$.status') st, json_extract_string(documentJson,'$.refDevice') dev, epoch({ts('eventTimestamp')}) t from {rd('smartparking.csv')}")
c.execute("create table iv as select * from (select sp, dev, st, t t0, lead(t) over (partition by sp order by t) t1 from pk) where st='occupied' and t1 is not null")
res={}
for g in (30,60,120):
    for dmin in (2,5,10):
        c.execute(f"""create or replace table m as with a as (select *, case when t0 - lag(t1) over (partition by sp order by t0) <= {g} then 0 else 1 end nw from iv),
          b as (select *, sum(nw) over (partition by sp order by t0) grp from a)
          select sp, any_value(dev) dev, min(t0) t0, max(t1) t1 from b group by sp, grp having max(t1)-min(t0) >= {dmin*60}""")
        r=c.sql("""with hrs as (select epoch(h) h from (select unnest(generate_series(timestamptz '2026-11-04 00:30:00+00', timestamptz '2026-11-09 23:30:00+00', interval 1 hour)) h)),
          o as (select dev,h,count(distinct sp) occ from m join hrs on t0<=h and t1>h group by 1,2), cap as (select dev,count(distinct sp) cap from pk group by 1)
          select right(dev,4), cap, round(100.0*max(occ)/cap) from o join cap using(dev) group by 1,2 order by 1""").fetchall()
        for dev,cap,p in r: res.setdefault((dev,cap),[]).append(p)
print('## parking peak occupancy % range over 9 debounce settings (merge first, then drop)')
for k,v in res.items(): print('  ',k,min(v),max(v))
