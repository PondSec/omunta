"""Summarize real sample times. Never turn extrapolations into measurements."""
import json
from pathlib import Path
import datetime

root = Path(__file__).resolve().parents[2]/'research/v21'
read = lambda name:json.loads((root/(name+'.json')).read_text())
before, after = read('before'), read('after')
dt = after['sampled_unix']-before['sampled_unix']
metrics = {}
for name, start in before['services'].items():
    end = after['services'][name]
    if name in ('full0','wallet-b'):
        continue  # these processes restarted
    diff = lambda k:end[k]-start[k]
    hourly = diff('volume_file_bytes')*3600/dt
    metrics[name] = dict(peak_mib=end['peak_rss_kib']/1024,rss_mib=end['rss_kib']/1024,
                         cpu_one_core_pct=round(100*diff('cpu_seconds')/dt,3),
                         net_rx=diff('rx_bytes'),net_tx=diff('tx_bytes'),
                         volume_delta_bytes_per_hour=round(hourly),extrapolated_gib_year=round(hourly*8760/2**30,2))
rows = [json.loads(line) for line in (root/'soak.jsonl').read_text().splitlines()]
times = [datetime.datetime.fromisoformat(r['utc']) for r in rows]
traffic = [json.loads(line) for line in (root/'traffic.jsonl').read_text().splitlines()]
print(json.dumps(dict(metrics=metrics,interval=dt,soak_seconds=(times[-1]-times[0]).total_seconds(),
    samples=len(times),start=rows[0]['step'],last=rows[-1]['step'],
    errors=sum('error' in r for r in rows),halts=sum(bool(r.get('halted')) for r in rows),
    conservation_failures=sum(r.get('conserved_locally') is False for r in rows),
    max_gap=max((b-a).total_seconds() for a,b in zip(times,times[1:])),
    burst_tps=sum(r['txs'] for r in traffic)/sum(r['seconds'] for r in traffic),
    elapsed_tps=sum(r['txs'] for r in traffic)/traffic[-1]['elapsed']),indent=2))
