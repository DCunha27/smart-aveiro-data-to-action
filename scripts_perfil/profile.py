import duckdb, sys
D=sys.argv[1]
c=duckdb.connect()
c.execute("PRAGMA memory_limit='3GB'; PRAGMA threads=4")
def q(s):
    print(c.sql(s).fetchall())
src=f"read_csv('{D}/roadsegments_stats.csv', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)"
c.execute(f"""create table rs as select entityId,
 to_timestamp(cast(json_extract_string(eventTimestamp,'$."$date"."$numberLong"') as bigint)/1000) ts,
 json_extract_string(documentJson,'$.sensorType') sensor,
 json_extract_string(documentJson,'$.vehicleCategory') cat,
 coalesce(json_extract_string(documentJson,'$.directionLane."$numberInt"'),json_extract_string(documentJson,'$.directionLane."$numberDouble"'),json_extract_string(documentJson,'$.directionLane')) dir,
 cast(coalesce(json_extract_string(documentJson,'$.averageVelocity."$numberDouble"'),json_extract_string(documentJson,'$.averageVelocity."$numberInt"'),json_extract_string(documentJson,'$.averageVelocity')) as double) v,
 cast(coalesce(json_extract_string(documentJson,'$.duration."$numberDouble"'),json_extract_string(documentJson,'$.duration."$numberInt"'),json_extract_string(documentJson,'$.duration')) as double) dur,
 cast(coalesce(json_extract_string(documentJson,'$.count."$numberDouble"'),json_extract_string(documentJson,'$.count."$numberInt"'),json_extract_string(documentJson,'$.count')) as double) cnt,
 json_extract_string(documentJson,'$.observedBy') obs
 from {src}""")
print('rows');q("select count(*),min(ts),max(ts),count(distinct entityId) from rs")
print('sensor');q("select sensor,count(*),count(distinct entityId),round(median(v),1),round(quantile_cont(v,0.95),1) from rs group by 1 order by 2 desc")
print('cat');q("select cat,count(*) from rs group by 1 order by 2 desc")
print('dir');q("select dir,count(*) from rs group by 1")
print('cnt');q("select cnt,count(*) from rs group by 1 order by 2 desc limit 5")
print('obs sample');q("select obs,count(*) from rs group by 1 order by 2 desc limit 8")
print('segments by volume quantiles');q("select quantile_cont(n,[0.1,0.25,0.5,0.75,0.9,0.99]),max(n),sum(n) from (select entityId,count(*) n from rs group by 1)")
print('segs with >=1000 obs / >=5000');q("select sum((n>=1000)::int),sum((n>=5000)::int),sum((n>=100)::int) from (select entityId,count(*) n from rs group by 1)")
print('seg x sensor multiplicity');q("select k,count(*) from (select entityId,count(distinct sensor) k from rs group by 1) group by 1 order by 1")
print('per day');q("select cast(ts as date) d,count(*),count(distinct entityId) from rs group by 1 order by 1")
print('per hour-of-day');q("select hour(ts) h,count(*) from rs group by 1 order by 1")
print('dur');q("select quantile_cont(dur,[0.01,0.5,0.99]),min(dur),max(dur),sum((dur<=0)::int) from rs")
print('dup');q("select count(*) from (select entityId,ts,dir,cat,sensor,count(*) n from rs group by all having n>1)")
print('top segs');q("select entityId,count(*) n,count(distinct sensor) from rs group by 1 order by 2 desc limit 10")
