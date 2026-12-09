"""Reconcile owned PostgreSQL timing lines with explicit per-request markers."""
import json,math,re,statistics,sys
from pathlib import Path
measure,log=map(Path,sys.argv[1:3]);data=json.loads(measure.read_text());assert data['production'] is False
marker_pid=data['marker_connection_pid'];active=None;samples={}
for line in log.read_text().splitlines():
    begin=re.search(r'rekap-sample-BEGIN-([^*]+)\*/',line)
    end=re.search(r'rekap-sample-END-([^*]+)\*/',line)
    if begin:
        assert active is None;active=begin[1].strip();assert active not in samples
        samples[active]={'sql_ms':0.0,'statements':0};continue
    if end:assert active==end[1].strip();active=None;continue
    pid=re.search(r'\[(\d+)\] LOG:',line)
    if active is None or not pid or int(pid[1])==marker_pid:continue
    duration=re.search(r'LOG:\s+duration:\s+([0-9.]+) ms',line)
    if duration:samples[active]['sql_ms']+=float(duration[1])
    if re.search(r'LOG:\s+(?:execute [^:]+:|statement:)',line):samples[active]['statements']+=1
assert active is None and len(samples)==400,len(samples)
percentile=lambda xs,q:sorted(xs)[math.ceil(len(xs)*q)-1]
for group in data['results'].values():
    for variant,rows in group['raw'].items():
        for row in rows:
            raw=samples[row['sample_key']];assert raw['statements']>0
            row.update(postgres_statements=raw['statements'],postgres_parse_bind_execute_ms=raw['sql_ms'],http_minus_server_sql_ms=row['ms']-raw['sql_ms'])
        sql=[r['postgres_parse_bind_execute_ms'] for r in rows]
        group['results'][variant].update(postgres_statements=sorted({r['postgres_statements'] for r in rows}),postgres_sql_p50_ms=statistics.median(sql),postgres_sql_p95_ms=percentile(sql,.95),postgres_sql_p99_ms=percentile(sql,.99),residual_p50_ms=statistics.median(r['http_minus_server_sql_ms'] for r in rows),negative_residual_samples=sum(r['http_minus_server_sql_ms']<0 for r in rows))
data['server_sql_timing']='Sum of parse/bind/execute server durations between owned per-request markers, excluding the marker connection; no production logs read.'
measure.write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps({k:v['results'] for k,v in data['results'].items()},indent=2))
