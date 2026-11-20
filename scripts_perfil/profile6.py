import duckdb, sys
D=sys.argv[1]; c=duckdb.connect()
num="cast(coalesce(json_extract_string(documentJson,'$.wait_time.\"$numberDouble\"'),json_extract_string(documentJson,'$.wait_time.\"$numberInt\"'),json_extract_string(documentJson,'$.wait_time')) as double)"
c.execute(f"create table w as select right(entityId,4) id, {num} w from read_csv('{D}/smartcrosswalk.csv', header=true, all_varchar=true, quote='\"', escape='\"', max_line_size=10000000)")
for R in (30,45,60):
    print(R, c.sql(f"select id, round(sum(w)/3600,1) tot_h, round(sum(greatest(w-{R},0))/3600,1) saved_h, round(100*sum(greatest(w-{R},0))/sum(w)) pct, sum((w>{R})::int) n_over, round(100*avg((w>{R})::int),1) pct_over from w where id in ('0011','0012','0009') and w is not null group by 1 order by 1").fetchall())
