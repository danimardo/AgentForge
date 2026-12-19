"""Contrato 006. Un origen por informe, sin cambios en la base de origen."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import time
import json
from pathlib import Path
import re
import sqlite3

TOKENS = ("input_new", "cache_read", "cache_write_5m", "cache_write_1h", "output_billed")
REQUIRED = {
    "attempt": "id project spec task number base start required",
    "link": "id attempt",
    "check": "id attempt name start end result",
    "decision": "id end result",
    "run": "id project role",
    "request": "id run",
    "quality": "id run result",
}
OPTIONAL = {
    "attempt": "technology work difficulty risk",
    "decision": "rework",
    "run": "task number base parent model effort outcome start end provider",
    "request": " ".join(TOKENS)+" confidence",
    "check": "run",
    "link": "parent",
}
SOURCE = {"run", "request", "quality"}


def validate(event):
    kind = event.get("kind") if isinstance(event, dict) else None
    if not isinstance(kind,str) or kind not in REQUIRED:
        raise ValueError("Tipo de evento desconocido")
    required = set(REQUIRED[kind].split())
    allowed = required | set(OPTIONAL.get(kind, "").split()) | {"kind"}
    if not required <= event.keys() or event.keys()-allowed:
        raise ValueError("Campos incorrectos en "+kind)
    for k, v in event.items():
        if v is None and k not in required:
            continue
        if k in (*TOKENS, "rework", "number", "start", "end"):
            if type(v) is not int or v < int(k=="number"):
                raise ValueError("Número inválido en "+k)
        elif k=="required":
            if not isinstance(v, list) or not v or any(not isinstance(i,str) or not re.fullmatch(r"[\w.-]{1,60}",i) for i in v):
                raise ValueError("Declara los controles requeridos")
        elif not isinstance(v,str) or not re.fullmatch(r"[\w./:@+-]{1,256}",v):
            raise ValueError("Identificador inválido en "+k)
    if kind=="attempt":
        from audit.models import KINDS, LEVELS, RISKS
        for field,choices in (('work',KINDS),('difficulty',LEVELS),('risk',RISKS)):
            if event.get(field) is not None and event[field] not in choices:
                raise ValueError('Clasificación inválida en '+field)
    if event.get("base") and not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}",event["base"]):
        raise ValueError("Se requiere el hash completo")
    if event.get("task") and not re.fullmatch(r"T\d+|OM-\d{2}",event["task"]):
        raise ValueError("Tarea inválida")
    if kind=="check" and event["result"] not in ("pass","fail","unknown"):
        raise ValueError("Control inválido")
    if kind=="decision" and event["result"] not in ("aceptado","devuelto","rechazado"):
        raise ValueError("Decisión inválida")
    if event.get("start") is not None and event.get("end") is not None and event["start"]>event["end"]:
        raise ValueError("Intervalo invertido")


def load(path):
    if path.suffix==".sqlite":
        from audit.record import read
        yield from read(path)
        return
    with path.open(encoding="utf-8-sig") as file:
        for line in file:
            if line.strip():
                yield json.loads(line)


def epoch(s):
    if s:
        value = datetime.fromisoformat(s)
        if value.tzinfo:
            return round(value.timestamp()*1000)


def native(path):
    db = sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        for r in db.execute("""SELECT run_id,project_id,role,task_id,attempt,base_commit,parent_run_id,
                              effective_model,effective_effort,outcome,started_at,ended_at,provider FROM run"""):
            yield dict(kind="run", id=r["run_id"], project=r["project_id"], role=r["role"],
                       task=r["task_id"], number=r["attempt"], base=r["base_commit"], parent=r["parent_run_id"],
                       model=r["effective_model"], effort=r["effective_effort"], outcome=r["outcome"],
                       start=epoch(r["started_at"]),end=epoch(r["ended_at"]),provider=r["provider"])
        for r in db.execute("SELECT request_key,run_id,confidence,"+",".join(TOKENS)+" FROM request"):
            yield dict(kind="request",id=r["request_key"],run=r["run_id"],confidence=r["confidence"],
                       **{k:r[k] for k in TOKENS})
        for r in db.execute("SELECT event_id,run_id,verdict FROM quality"):
            yield dict(kind="quality",id=r["event_id"],run=r["run_id"],result=r["verdict"])
    finally:
        db.close()


def intervals(pairs):
    counts = Counter()
    for a,b in pairs:
        counts[a] += 1
        counts[b] -= 1
    dist = Counter()
    prev = level = 0
    for t,delta in sorted(counts.items()):
        if level:
            dist[level] += t-prev
        level += delta
        prev = t
    return dict(union_ms=sum(dist.values()),sum_ms=sum(k*v for k,v in dist.items()),
                simultaneous_ms=sum(v for k,v in dist.items() if k>=2),peak=max(dist,default=0))


def usage(requests):
    return {"requests":len(requests),
            "measured":sum(r.get("confidence")=="measured" for r in requests),
            "tokens":{k:sum(r[k] for r in requests) if requests and all(r.get(k) is not None for r in requests) else None
                      for k in TOKENS}}


def reference(value):
    return hashlib.sha256(value.encode()).hexdigest()[:16] if value else None


def analyze(events, database=None):
    rows = defaultdict(dict)
    def insert(e):
        validate(e)
        table = rows[e["kind"]]
        if table.setdefault(e["id"],e)!=e:
            raise ValueError("Conflicto de identidad en "+e["kind"])
    for e in events:
        if database and e.get("kind") in SOURCE:
            raise ValueError("Dos orígenes para la misma medición")
        insert(e)
    if database:
        for e in native(database):
            insert(e)
    runs, attempts, links = rows["run"],rows["attempt"],rows["link"]
    if set(rows["decision"])-attempts.keys():
        raise ValueError("Decisión sin intento")
    units = [(a["project"],a["spec"],a["task"],a["number"]) for a in attempts.values()]
    if len(set(units))!=len(units):
        raise ValueError("Intento duplicado")
    groups, checks, requests, quality = (defaultdict(list) for _ in range(4))
    for kind, dest in (("request",requests),("quality",quality)):
        for r in rows[kind].values():
            if r["run"] not in runs:
                raise ValueError("Evento sin ejecución")
            dest[r["run"]].append(r)
    for rid,link in links.items():
        run, a = runs.get(rid), attempts.get(link["attempt"])
        if not run or not a:
            raise ValueError("Enlace huérfano")
        if any(run.get(k) is not None and run[k]!=a[k] for k in ("project","task","number","base")):
            raise ValueError("El enlace contradice la fuente")
        if run.get("parent") and link.get("parent") and run["parent"]!=link["parent"]:
            raise ValueError("Padre incompatible")
        parent = link.get("parent") or run.get("parent")
        seen = {rid}
        while parent:
            if parent in seen or parent not in runs or runs[parent]["project"]!=a["project"]:
                raise ValueError("Cadena de padres inválida")
            seen.add(parent)
            parent = links.get(parent,{}).get("parent") or runs[parent].get("parent")
        groups[a["id"]].append(rid)
    for c in rows["check"].values():
        key = c["attempt"]
        if key not in attempts or c.get("run") and c["run"] not in groups[key]:
            raise ValueError("Control sin vínculo")
        checks[key].append(c)
    results = []
    for key,a in attempts.items():
        decision = rows["decision"].get(key,{})
        end = decision.get("end")
        if end is not None and end<a["start"]:
            raise ValueError("Cierre anterior al inicio")
        missing, spans, roles = [], [], defaultdict(list)
        executions = []
        for rid in groups[key]:
            run = runs[rid]
            roles[run["role"]].extend(requests[rid])
            parent = links[rid].get("parent") or run.get("parent")
            executions.append(dict(ref=reference(rid), parent=reference(parent), role=run["role"],
                                   provider=run.get("provider"), model=run.get("model"), effort=run.get("effort"),
                                   verdicts=sorted({v["result"] for v in quality[rid]}),
                                   outcome=run.get("outcome"), **usage(requests[rid])))
            begin,finish = run.get("start"),run.get("end")
            if begin is None or finish is None:
                missing.append("duración")
            elif begin<a["start"] or end is not None and finish>end:
                raise ValueError("Ejecución fuera del intento")
            elif run["role"]!="coordinador":
                spans.append((begin,finish))
            if not requests[rid]:
                missing.append("peticiones")
            if run["role"] in ("implementador","agy"):
                verdicts = {v["result"] for v in quality[rid]}
                if run.get("outcome"):
                    verdicts.add(run["outcome"])
                if verdicts!={"aceptado"}:
                    missing.append("veredicto de implementación")
        if groups[key] and not any(runs[rid]["role"] not in ("coordinador","revisor","validador") for rid in groups[key]):
            missing.append("ejecución de trabajo")
        if not groups[key]:
            missing.append("ejecuciones")
        if decision.get("result")!="aceptado":
            missing.append("aceptación")
        for c in checks[key]:
            if c["start"]<a["start"] or end is not None and c["end"]>end:
                raise ValueError("Control fuera del intento")
        for name in set(a["required"])|{c["name"] for c in checks[key]}:
            subset = [c for c in checks[key] if c["name"]==name]
            last = max((x["end"] for x in subset),default=None)
            if not subset or any(c["result"]!="pass" for c in subset if c["end"]==last):
                missing.append("control/"+name)
        total = usage([r for rs in roles.values() for r in rs])
        if None in total["tokens"].values() or total["measured"]!=total["requests"]:
            missing.append("medición completa")
        results.append(dict(project=a["project"],spec=a["spec"],task=a["task"],number=a["number"],
            base=a["base"],closed_ms=end,decision=decision.get("result"),wall_ms=end-a["start"] if end is not None else None,
            technology=a.get('technology'),work=a.get('work'),difficulty=a.get('difficulty'),
            risk=a.get('risk'),rework=decision.get('rework'),required=a['required'],
            executions=sorted(executions,key=lambda r:r["ref"]),
            checks=[dict(name=c["name"], result=c["result"], run=reference(c.get("run")),
                         elapsed_ms=c["end"]-c["start"]) for c in sorted(checks[key],key=lambda c:c["id"])],
            controls=intervals((c["start"],c["end"]) for c in checks[key]),
            agent_intervals=intervals(spans),by_role={k:usage(v) for k,v in roles.items()},
            failures=sum(c["result"]=="fail" for c in checks[key]),
            missing=sorted(set(missing)),complete=not missing,**total))
    unlinked = runs.keys()-links.keys()
    return dict(schema=1, runs=len(runs),requests=len(rows["request"]),quality=len(rows["quality"]),
                unlinked_runs=len(unlinked),unlinked_usage=usage([r for rid in unlinked for r in requests[rid]]),
                attempts=results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("events",type=Path,nargs="?")
    parser.add_argument("--db",type=Path)
    parser.add_argument("--archive", action="store_true")
    args = parser.parse_args()
    if not args.events and not args.db:
        parser.error("Se requiere una fuente")
    before = time.perf_counter_ns()
    result = analyze(load(args.events) if args.events else [],args.db)
    elapsed = time.perf_counter_ns()-before
    if args.archive:
        from audit.knowledge import archive,database
        db = database()
        try:
            with db:
                result["cut"] = archive(db,"trace/v1",result)
        finally:
            db.close()
    result["analysis_ms"] = round(elapsed/1e6,3)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
