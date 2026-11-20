import duckdb, sys, csv, json, math
D=sys.argv[1]
c=duckdb.connect(); c.execute("PRAGMA memory_limit='3GB'")
def q(t,s):
    print('##',t)
    for r in c.sql(s).fetchall(): print('  ',r)
def num(col,k): return f"cast(coalesce(json_extract_string({col},'$.{k}.\"$numberDouble\"'),json_extract_string({col},'$.{k}.\"$numberInt\"'),json_extract_string({col},'$.{k}')) as double)"
def ts(col): return f"to_timestamp(cast(json_extract_string({col},'$.\"$date\".\"$numberLong\"') as bigint)/1000)"
def rd(f): return f"read_csv('{D}/{f}', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)"
csv.field_size_limit(10**9)
def m(lon1,lat1,lon2,lat2): return math.hypot((lon2-lon1)*math.cos(math.radians(lat1))*111320,(lat2-lat1)*110540)
# crosswalk centroids and widths
cw={}
for r in csv.DictReader(open(f'{D}/reference-entities/SmartCrosswalk.csv')):
    co=json.loads(r['location'])['coordinates'][0]
    cx=sum(p[0] for p in co)/len(co); cy=sum(p[1] for p in co)/len(co)
    cw[r['entityId'][-4:]]=(cx,cy,r['roadName'],r['refCrosswalk'])
cwlen={}
for r in csv.DictReader(open(f'{D}/reference-entities/Crosswalk.csv')):
    co=json.loads(r['location'])['coordinates'][0]
    d=max(m(*a,*b) for a in co for b in co); cwlen[r['entityId']]=d
segs=[]
for r in csv.DictReader(open(f'{D}/reference-entities/RoadSegment.csv')):
    co=json.loads(r['location'])['coordinates']; segs.append((r['entityId'],r['name'],co))
c.execute(f"create table n as select entityId, count(*) n from (select entityId from {rd('roadsegments_stats.csv')}) group by 1")
nobs=dict(c.sql("select entityId,n from n").fetchall())
for k in ['0011','0012','0009','0019']:
    cx,cy,road,ref=cw[k]
    near=sorted(((min(m(cx,cy,*p) for p in co),e,nm) for e,nm,co in segs))[:3]
    inbox = -8.661<=cx<=-8.639 and 40.626<=cy<=40.646
    print(k,road,round(cx,5),round(cy,5),'inbox',inbox,'diag_m',round(cwlen.get(ref,0),1),[(round(d),e[-5:],nm,nobs.get(e,0)) for d,e,nm in near])
c.execute(f"create table w as select right(entityId,4) id, {num('documentJson','wait_time')} w, {num('documentJson','traverse_time')} t, {ts('eventTimestamp')} ts from {rd('smartcrosswalk.csv')}")
q('wait histogram 0011 (10s bins, w>5)', "select floor(w/10)*10 b, count(*) from w where id='0011' and w>5 group by 1 order by 1")
q('wait histogram 0012', "select floor(w/10)*10 b, count(*) from w where id='0012' and w>5 group by 1 order by 1")
q('share waiting >5s, max-ish (p99 of waiters), mean wait of waiters', "select id, count(*) n, round(100*avg((w>5)::int),1) pct_wait, round(quantile_cont(case when w>5 then w end,0.95)) p95w, round(avg(case when w>5 then w end)) meanw, round(sum(w)/3600,1) hours_week_obs, round(sum(w)/3600/avg((w is not null)::int),1) hours_week_scaled from w where id in ('0011','0012','0009','0019') group by 1")
q('traverse speed check', "select id, round(quantile_cont(t,0.5),1), round(quantile_cont(t,0.9),1), round(quantile_cont(t,0.99),1) from w where id in ('0011','0012','0009','0019') group by 1")
q('sat vs weekday 0011', "select dayofweek(ts) in (0,6) wkend, count(*), round(quantile_cont(w,0.9),1) from w where id='0011' group by 1")
