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
    co=json.loads(r['location'])['coordinates']; L=0
    for (x1,y1),(x2,y2) in zip(co,co[1:]): L+=math.hypot((x2-x1)*math.cos(math.radians(y1))*111320,(y2-y1)*110540)
    rows.append((r['entityId'],L,r['name'],r['oneway'],float(r['totalLaneNumber']),float(json.loads(r['maxAllowedVelocity'])[0]),co[0][0],co[0][1]))
c.execute("create table ref(entityId varchar,len double,name varchar,oneway varchar,lanes double,vmax double,lon double,lat double)")
c.executemany("insert into ref values (?,?,?,?,?,?,?,?)",rows)
c.execute(f"""create table rs as select entityId, json_extract_string(documentJson,'$.sensorType') sensor, json_extract_string(documentJson,'$.vehicleCategory') cat,
 {num('documentJson','directionLane')} dir, {num('documentJson','averageVelocity')} v, {num('documentJson','duration')} dur, {ts('eventTimestamp')} ts from {rd('roadsegments_stats.csv')}""")
q('weekday hourly share (Mon-Fri)', "select hour(ts) h, count(*) from rs where dayofweek(ts) between 1 and 5 group by 1 order by 1")
q('dense segs (>=1000) by street', "select name, count(*) segs, round(sum(len)) m, sum(n) obs from ref join (select entityId,count(*) n from rs group by 1 having n>=1000) using(entityId) group by 1 order by 4 desc limit 25")
q('dense totals', "select count(*), round(sum(len)/1000,1), min(lon),max(lon),min(lat),max(lat) from ref join (select entityId,count(*) n from rs group by 1 having n>=1000) using(entityId)")
q('camera vs radar counts on shared segs (ratio cam/radar quantiles)', "select count(*), quantile_cont(r,[0.1,0.5,0.9]) from (select entityId, sum((sensor='Camera')::int)*1.0/nullif(sum((sensor='Radar')::int),0) r from rs group by 1 having sum((sensor='Camera')::int)>200 and sum((sensor='Radar')::int)>200)")
q('between-weekday CV of 17-18h count on dense segs', "select quantile_cont(cv,[0.25,0.5,0.75]) from (select entityId, stddev(n)/avg(n) cv from (select entityId, cast(ts as date) d, count(*) n from rs where hour(ts)=17 and dayofweek(ts) between 1 and 5 group by 1,2) group by 1 having avg(n)>=100 and count(*)>=4)")
q('segs with >=100 veh/h at 17h weekday avg', "select count(*) from (select entityId, count(*)/count(distinct cast(ts as date)) a from rs where hour(ts)=17 and dayofweek(ts) between 1 and 5 group by 1 having a>=100)")
q('speeding via implied speed len/dur (dur>2,len>30), dense streets', "select name, round(avg(vmax)*3.6) lim, count(*) n, round(100*avg((len/dur>vmax)::int),1) pct_over, round(100*avg((len/dur>vmax*1.3)::int),1) pct_over30, round(quantile_cont(len/dur,0.85)*3.6) v85 from rs join ref using(entityId) where dur>2 and len>30 and len/dur<45 group by 1 having n>5000 order by pct_over30 desc limit 12")
q('trucks by street', "select name, sum((cat='C')::int) trucks, round(100*avg((cat='C')::int),1) pct from rs join ref using(entityId) group by 1 having count(*)>5000 order by 2 desc limit 6")
c.execute("drop table rs")
# crosswalks
c.execute(f"create table cw as select entityId, {num('documentJson','wait_time')} w, {num('documentJson','traverse_time')} t, {ts('eventTimestamp')} ts from {rd('smartcrosswalk.csv')}")
q('cw ref', f"select entityId, roadName, observedBy from read_csv('{D}/reference-entities/SmartCrosswalk.csv',header=true,all_varchar=true) where entityId like '%0011' or entityId like '%0012' or entityId like '%0002' or entityId like '%0023'")
q('cw all', "select right(entityId,4) id, count(*) n, round(100*avg((w is null)::int)) nullpct, round(quantile_cont(w,0.5),1) p50, round(quantile_cont(w,0.9),1) p90, round(100*avg((w>30)::int),1) pct30 from cw group by 1 order by p90 desc limit 8")
q('cw 0011/0012 hourly', "select right(entityId,4) id, hour(ts) h, count(*) n, round(quantile_cont(w,0.5),1), round(quantile_cont(w,0.9),1) from cw where right(entityId,4) in ('0011','0012') and hour(ts) between 7 and 20 group by 1,2 order by 1,2")
# parking debounce
c.execute(f"create table pk as select entityId, json_extract_string(documentJson,'$.status') st, {num('documentJson','duration')} dur, json_extract_string(documentJson,'$.refDevice') dev, {ts('eventTimestamp')} ts from {rd('smartparking.csv')}")
q('pk stays dist (free events dur>0)', "select count(*), quantile_cont(dur,[0.25,0.5,0.75,0.9]), round(100*avg((dur<120)::int)) pct_lt2min, sum((dur>=300)::int) stays5min from pk where st='free' and dur>0")
q('pk per device', "select dev, count(distinct entityId) spots, sum((st='free' and dur>=300)::int) stays, round(median(case when st='free' and dur>=300 then dur end)/60) med_min from pk group by 1 order by 2 desc")
c.execute("""create table occ as select dev, entityId, ts-to_seconds(cast(dur as bigint)) t0, ts t1 from pk where st='free' and dur>=300""")
q('pk peak occupancy by device (hourly, stays>=5min)', """with hrs as (select unnest(generate_series(timestamptz '2026-11-04 00:00:00+00', timestamptz '2026-11-09 23:00:00+00', interval 1 hour)) h),
 o as (select dev,h,count(distinct entityId) occ from occ join hrs on t0<=h and t1>h group by 1,2), cap as (select dev,count(distinct entityId) cap from pk group by 1)
 select dev,cap, max(occ) peak, round(100.0*max(occ)/cap) peakpct, round(100.0*avg(occ)/cap) avgpct, sum((occ>=0.9*cap)::int) hours_ge90 from o join cap using(dev) group by 1,2 order by cap desc""")
