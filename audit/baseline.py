"""Auditoría local. Solo se escriben agregados en la carpeta de salida."""
import argparse
import csv
import hashlib
import json
import math
import re
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from statistics import median

from audit.report import report


def lines(path):
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            if line.strip():
                yield json.loads(line)


def p95(values):
    return sorted(values)[math.ceil(len(values)*.95)-1] if values else None


def windows(spans):
    """Unión y concurrencia dentro de cada sesión. Intervalos semiabiertos."""
    events = defaultdict(Counter)
    for session, start, end in spans:
        if end < start:
            raise ValueError("Intervalo invertido")
        events[session][start] += 1
        events[session][end] -= 1
    dist = Counter()
    for changes in events.values():
        level, prev = 0, None
        for moment, delta in sorted(changes.items()):
            if level and moment > prev:
                dist[level] += (moment-prev).total_seconds()
            level += delta
            prev = moment
    return dict(sorted(dist.items()))


def telemetry(folder):
    db = (folder/"telemetria/modelos.sqlite").resolve()
    conn = sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("pragma query_only=ON")
        conn.execute("begin")
        def select(sql):
            return [dict(row) for row in conn.execute(sql)]
        roles = select("""select role,count(*) requests,sum(input_new) fresh,
            sum(cache_write_5m) w5,sum(cache_write_1h) w60,sum(cache_read) reads,
            sum(output_billed) output, count(reasoning_info) reasoning_known,
            count(actual_usd_nano) actual_known,count(equivalent_usd_nano) equivalent_known
            from request join run using(run_id) group by role order by requests desc""")
        coverage = select("""select count(*) runs,count(task_id) tasks,count(duration_ms) durations,
            count(outcome) outcomes,count(base_commit) commits,count(parent_run_id) parents,
            count(distinct session_id) sessions from run""")[0]
        period = select("""select min(at_utc) first,max(at_utc) last,count(*) n,
            count(distinct request_key) unique_keys from request""")[0]
        if sum(r['requests'] for r in roles) != period['n']:
            raise ValueError("Peticiones sin ejecución asociada")
        spans = [(sid,datetime.fromisoformat(a),datetime.fromisoformat(b))
                 for sid,a,b in conn.execute("""select session_id,started_at,ended_at from run
                 where role!='coordinador' and duration_ms is not null and session_id is not null""")]
    finally:
        conn.close()
    snapshots = {}
    naive = records = 0
    for row in lines(folder/"verification/modelos.jsonl"):
        n = sum(v["peticiones"] for v in row["por_modelo_agente"].values())
        naive += n
        records += 1
        key = row["sesion"],row["agente"]
        if key not in snapshots or snapshots[key][0] <= row['ts']:
            snapshots[key] = row["ts"],n
    errors = list(lines(folder/"telemetria/errores.jsonl"))
    shadow = list(lines(folder/"telemetria/sombra.jsonl"))
    return dict(roles=roles,coverage=coverage,period=period,overlap_s=windows(spans),
                snapshot_rows=records, agents=len(snapshots), naive=naive,
                latest=sum(n for ts,n in snapshots.values()),
                sql_agents=sum(r['requests'] for r in roles if r['role']!='coordinador'),
                errors=len(errors),missing_transcripts=sum("transcripción del subagente no disponible" in
                r['mensaje'] for r in errors), shadow=len(shadow),
                comparable=sum(r['coincide'] is not None for r in shadow))


def family(cmd):
    verbs = re.findall(r'\bcargo\s+(nextest|clippy|check|test|build|fmt|deny|tree)\b',cmd)
    if len(verbs)>1:
        return "multiple"
    return verbs[0] if verbs else "otros"


def summarize(rows):
    waits = [int(x["espera_s"]) for x in rows]
    times = [int(x["duracion_s"]) for x in rows]
    paired = [(int(x["compilacion_s"]),t) for x,t in zip(rows,times) if x.get("compilacion_s")]
    valid = [(c,t) for c,t in paired if 0 <= c <= t]
    return dict(n=len(rows),wait=sum(waits),elapsed=sum(times),median=median(times),
                p95=p95(times),wait95=p95(waits),long_wait=sum(v>=60 for v in waits),
                wait_over_run=sum(w>t for w,t in zip(waits,times)), wait_long_s=sum(w for w in waits if w>=60),
                nonzero=sum(int(x['codigo'])!=0 for x in rows),
                locks=sum(int(x["bloqueos"]) for x in rows) if 'bloqueos' in rows[0] else None,
                paired=len(valid),invalid=len(paired)-len(valid),
                compile=sum(c for c,t in valid),paired_time=sum(t for c,t in valid))


def cargo(path):
    with path.open(encoding="utf-8-sig",newline="") as stream:
        raw = list(csv.DictReader(stream))
    rows = [r for r in raw if not re.search(r'cargo\s+--version|Write-Output .Finished', r['orden'])]
    groups = defaultdict(list)
    for r in rows:
        groups["total"].append(r)
        if r["codigo"]=="0":
            groups["ok/"+r.get("fase","sin clasificar")].append(r)
        groups["fase/"+r.get('fase','sin clasificar')].append(r)
        groups["orden/"+family(r['orden'])].append(r)
    return dict(raw=len(raw),excluded=len(raw)-len(rows),first=min(r["inicio"] for r in rows),
                last=max(r["inicio"] for r in rows),stats={k:summarize(v) for k,v in sorted(groups.items())})


def inventory(root):
    result = []
    for label,sub in [('Tauri','Capacitor-Tauri/Prompts'),('SvelteKit','SvelteKit/Prompts'),
                      ('Wails','Wails/prompts'),('Común','_comun')]:
        base = root/sub
        if not base.is_dir():
            raise FileNotFoundError(base)
        for file in sorted(base.rglob('*')):
            rel = file.relative_to(base)
            if any(part.startswith('.') for part in rel.parts) or not file.is_file():
                continue
            if file.suffix.lower() not in {'.md','.ps1','.sh','.json','.sql','.mjs'}:
                continue
            data = file.read_bytes()
            body = data.decode('utf-8-sig').splitlines()
            row = dict(package=label,file=rel.as_posix(),bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
            for key,pattern in [('three',r'3 entregas'),('four',r'4 subagentes'),('shared',r'_comun'),
                                ('hook',r'SubagentStop'),('runs',r'runs\.jsonl'),('headless','headless')]:
                row[key]=[i for i,line in enumerate(body,1) if re.search(pattern,line,re.I)]
            result.append(row)
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--lexvox',type=Path,required=True)
    parser.add_argument('--library',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    base = args.lexvox/'.local'
    dest = args.out.resolve()
    for source in (args.lexvox,args.library):
        if dest.is_relative_to(source.resolve()):
            parser.error('La salida debe estar fuera de las fuentes')
    data = telemetry(base)
    for key,name in [('v1','ejecuciones.csv'),('v2','ejecuciones-v2.csv')]:
        data[key] = cargo(base/'arnes'/name)
    inv = inventory(args.library)
    dest.mkdir(parents=True,exist_ok=True)
    for name,obj in [('baseline',data),('inventory',inv)]:
        (dest/(name+'.json')).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (dest/"resumen.md").write_text(report(data,inv),encoding="utf-8")
    print(len(inv),'archivos inventariados,',data['period']['n'],'peticiones')


if __name__ == '__main__':
    main()
