import duckdb, sys
D=sys.argv[1]
c=duckdb.connect()
c.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4")
def q(t,s):
    print(t, c.sql(s).fetchall())
def num(col,k): return f"cast(coalesce(json_extract_string({col},'$.{k}.\"$numberDouble\"'),json_extract_string({col},'$.{k}.\"$numberInt\"'),json_extract_string({col},'$.{k}')) as double)"
def rd(f): return f"read_csv('{D}/{f}', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)"
# segment lengths from reference
import csv, json, math
csv.field_size_limit(10**9)
rows=[]
for r in csv.DictReader(open(f'{D}/reference-entities/RoadSegment.csv')):
    co=json.loads(r['location'])['coordinates']; L=0
    for (x1,y1),(x2,y2) in zip(co,co[1:]):
        L+=math.hypot((x2-x1)*math.cos(math.radians(y1))*111320,(y2-y1)*110540)
    rows.append((r['entityId'],L,r['name'],r['oneway'],r['totalLaneNumber'],r['maxAllowedVelocity']))
c.execute("create table ref(entityId varchar,len double,name varchar,oneway varchar,lanes varchar,vmax varchar)")
c.executemany("insert into ref values (?,?,?,?,?,?)",rows)
q('ref', "select count(*), round(sum(len)/1000,1), round(median(len)), count(distinct name), sum((oneway='true')::int) from ref")
q('lanes', "select lanes,count(*) from ref group by 1 order by 2 desc")
q('vmax', "select vmax,count(*) from ref group by 1 order by 2 desc limit 8")
c.execute(f"""create table rs as select entityId, json_extract_string(documentJson,'$.sensorType') sensor, {num('documentJson','averageVelocity')} v, {num('documentJson','duration')} dur,
 to_timestamp(cast(json_extract_string(eventTimestamp,'$."$date"."$numberLong"') as bigint)/1000) ts from {rd('roadsegments_stats.csv')}""")
q('implied speed (len/dur, m/s) vs reported by sensor', "select sensor, round(median(len/dur),2) implied, round(median(v),2) reported, round(median(v/(len/dur)),2) ratio, count(*) from rs join ref using(entityId) where dur>1 group by 1")
q('observed network km (segs>=100 obs)', "select count(*), round(sum(len)/1000,1) from ref where entityId in (select entityId from rs group by 1 having count(*)>=100)")
q('weekday 8-9 veh/h on top segs', "select quantile_cont(n,[0.5,0.9,1.0]) from (select entityId, cast(ts as date) d, count(*) n from rs where hour(ts)=8 and dayofweek(ts) between 1 and 5 group by 1,2)")
c.execute("drop table rs")
# crosswalk
c.execute(f"create table cw as select entityId, {num('documentJson','wait_time')} w, {num('documentJson','traverse_time')} t, json_extract_string(documentJson,'$.from') f, json_extract_string(documentJson,'$.to') t2 from {rd('smartcrosswalk.csv')}")
q('cw', "select count(*),count(distinct entityId),sum((w is null)::int), quantile_cont(w,[0.5,0.9,0.99]), quantile_cont(t,[0.5,0.9]) from cw")
q('cw per entity', "select entityId,count(*),round(quantile_cont(w,0.9),1) from cw group by 1 order by 2 desc limit 12")
# parking
c.execute(f"create table pk as select entityId, json_extract_string(documentJson,'$.status') st, {num('documentJson','duration')} dur, json_extract_string(documentJson,'$.refDevice') dev from {rd('smartparking.csv')}")
q('pk', "select count(*),count(distinct entityId),count(distinct dev) from pk")
q('pk status', "select st,count(*),round(median(dur)) from pk group by 1")
q('pk keys', f"select json_keys(documentJson) from {rd('smartparking.csv')} limit 1")
# tourist
q('zones', f"select entityId, name from read_csv('{D}/reference-entities/TouristZone.csv', header=true, all_varchar=true)")
q('visits by zone', f"select json_extract_string(documentJson,'$.refZone') z,count(*) from {rd('touriststats_visits.csv')} group by 1 order by 2 desc")
q('refs', f"select (select count(*) from read_csv('{D}/reference-entities/SmartCrosswalk.csv',header=true,all_varchar=true)), (select count(*) from read_csv('{D}/reference-entities/Crosswalk.csv',header=true,all_varchar=true)), (select count(*) from read_csv('{D}/reference-entities/Sidewalk.csv',header=true,all_varchar=true))")
