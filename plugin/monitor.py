"""Local CCAM adapter. Never persist raw command output."""
import datetime as dt
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time


def folder():
    root = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share")) / "AgentForge"
    root.mkdir(exist_ok=True, parents=True)
    return root


def connect():
    db = sqlite3.connect(folder() / "monitor.sqlite", timeout=3)
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE IF NOT EXISTS state(k TEXT PRIMARY KEY,v TEXT)")
    return db


def get(db, key, default=None):
    row = db.execute("SELECT v FROM state WHERE k=?", (key,)).fetchone()
    return json.loads(row[0]) if row else default


def put(db, key, value):
    db.execute("INSERT OR REPLACE INTO state VALUES(?,?)", (key, json.dumps(value)))


def instant(value):
    try:
        date = dt.datetime.fromisoformat(value)
        if date.year >= 2000 and date.tzinfo:
            return int(date.timestamp())
    except (ValueError, TypeError, OverflowError, OSError):
        pass
    return None


def window(raw):
    raw = raw or {}
    p = raw.get("percent")
    valid = raw.get("known") is True and type(p) in (int, float) and 0 <= p <= 100
    reset = instant(raw.get("resets_at"))
    local = dt.datetime.fromtimestamp(reset).strftime("%d/%m %H:%M") if reset else None
    return dict(p=p if valid else None, reset=reset, local=local)


def normalize(rows, previous):
    if not isinstance(rows, list) or not rows:
        raise ValueError("CCAM")
    old = {r["name"]: r for r in previous}
    result = []
    for r in rows:
        name = r["name"][:100]
        status = r.get("status")
        if status not in ("ok", "logged_out", "expired", "network_error", "unauthorized"):
            status = "unknown"
        limits = r.get("limits") or {}
        entry = dict(name=name, status=status, at=instant(r.get("at")),
                     five=window(limits.get("five_hour")), week=window(limits.get("weekly")),
                     models=[dict(name=m["name"][:50], **window(m.get("window")))
                             for m in limits.get("scoped") or []])
        if status != "ok" and name in old:
            entry = dict(old[name], status=status)
        result.append(entry)
    return result


def query(mode):
    cmd = ["ccam", "usage", "--json"]
    if mode == "cache":
        cmd += ["--source", "cache"]
    else:
        cmd += ["--source", "live", "--no-cache"]
        if mode == "renew":
            cmd.append("--refresh")
    run = subprocess.run(cmd, capture_output=True, timeout=45 if mode == "renew" else 18,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return json.loads(run.stdout)


DEFAULTS = {"days": 30, "visible": 60, "active": 300, "idle": 900}


def settings(db):
    return {**DEFAULTS, **get(db, "settings", {})}


def aggregate(db, event):
    # One row per UTC day and set of dimensions. No message or session identifier.
    day = dt.datetime.fromtimestamp(event["finish"]/1000, dt.timezone.utc).date().isoformat()
    key = json.dumps([day]+[event.get(k) for k in
        ("project","technology","role","model","effort","kind","parallel","check","state")])
    totals = db.execute("SELECT data FROM daily WHERE k=?", (key,)).fetchone()
    values = json.loads(totals[0]) if totals else {}
    values["events"] = values.get("events", 0)+1
    if event.get("start") is not None and event["finish"] >= event["start"]:
        values["sum_ms"] = values.get("sum_ms", 0)+event["finish"]-event["start"]
        values["timed"] = values.get("timed", 0)+1
    for field in ("input","output","cache","written"):
        if event.get(field) is not None:
            values[field] = values.get(field, 0)+event[field]
            values[field+"_observed"] = values.get(field+"_observed", 0)+1
    db.execute("INSERT OR REPLACE INTO daily VALUES(?,?)", (key,json.dumps(values)))


def history(db, accounts, now):
    db.execute("""CREATE TABLE IF NOT EXISTS history(
       name TEXT, at INTEGER, data TEXT, PRIMARY KEY(name,at))""")
    days = settings(db)["days"]
    cutoff = now - days * 86400
    db.execute("CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, at INTEGER, data TEXT)")
    db.execute("CREATE INDEX IF NOT EXISTS by_time ON events(at)")
    db.execute("CREATE TABLE IF NOT EXISTS daily(k TEXT PRIMARY KEY, data TEXT)")
    if days and not get(db,"daily_initialized"):
        db.execute("INSERT OR IGNORE INTO state VALUES('daily_initialized','true')")
        if db.execute("SELECT changes()").fetchone()[0]:
            for (raw,) in db.execute("SELECT data FROM events"):
                aggregate(db, json.loads(raw))
    db.execute("CREATE TABLE IF NOT EXISTS context_events(id TEXT PRIMARY KEY, at INTEGER, data TEXT)")
    db.execute("CREATE INDEX IF NOT EXISTS context_time ON context_events(at)")
    for table in ("events", "history", "context_events"):
        db.execute("DELETE FROM "+table+" WHERE at < ?", (cutoff,))
        if not days:
            db.execute("DELETE FROM "+table)
    if days:
        for a in accounts:
            if a["status"] == "ok" and a["at"] and cutoff <= a["at"] <= now+60:
                db.execute("INSERT OR IGNORE INTO history VALUES(?,?,?)",
                           (a["name"], a["at"], json.dumps(a)))


def configure(db, args):
    with db:
        cfg = settings(db)
        if args == ["clear"]:
            history(db, [], int(time.time()))
            db.execute("DELETE FROM daily")
            db.execute("DELETE FROM history")
            db.execute("DELETE FROM state WHERE k='accounts'")
            for table in ("events", "activity", "context_events"):
                if db.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone():
                    db.execute("DELETE FROM " + table)
        elif args:
            key, raw = args
            value = int(raw)
            if key not in cfg or not (0 <= value <= 365 if key == "days" else 60 <= value <= 86400):
                raise ValueError("days 0..365, intervals 60..86400")
            cfg[key] = value
            put(db, "settings", cfg)
            if key == "days":
                history(db, [], int(time.time()))
        print(json.dumps(cfg))


def quotas(db, mode, interval=60):
    now = int(time.time())
    db.execute("BEGIN IMMEDIATE")
    prev = get(db, "accounts", [])
    until = get(db, "lease", 0)
    last = get(db, "last", 0)
    due = any(last < w["reset"] <= now for r in prev
              for w in [r["five"], r["week"], *r["models"]] if w["reset"])
    if until > now or (mode == "cache" and prev) or (
            mode == "poll" and now-last < interval and not due):
        db.commit()
        return dict(accounts=prev, busy=until > now, error=get(db, "error", False))
    put(db, "lease", now+55)
    db.commit()
    error = False
    try:
        prev = normalize(query(mode), prev)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
        error = True
    with db:
        history(db, prev, now)
        put(db, "accounts", prev)
        put(db, "lease", 0)
        put(db, "error", error)
        if mode != "cache":
            put(db, "last", now)
    return dict(accounts=prev, busy=False, error=error)


FIELDS = "profile project technology spec phase session agent role model effort parallel kind check state start finish input output cache written".split()


def save_events(db, rows):
    import hashlib
    now = int(time.time())
    with db:
        history(db, [], now)
        days = settings(db)["days"]
        if not days:
            return
        for row in rows:
            event = {k: row.get(k) for k in FIELDS}
            key = hashlib.sha256(row["id"].encode()).hexdigest()
            event["session"] = hashlib.sha256(row["session"].encode()).hexdigest()[:12]
            at = int(event["finish"]/1000)
            if now-days*86400 <= at <= now+60:
                if row.get('kind')=='context':
                    import re
                    if (row.get('category') not in ('normas','spec','arnés','documentación','mensaje')
                            or not re.fullmatch(r'principal|A[0-9]+',str(row.get('agent')))
                            or not all(type(row.get(k)) is int and row[k]>=0 for k in ('batch','document'))):
                        continue
                    data={k:row[k] for k in ('batch','document','category','agent','project')}
                    data.update(session=event['session'],partial=bool(row.get('partial')),
                                role=row['role'] if row.get('role') in ('Coordinador','Implementador','Revisor','Director','Validador') else 'Subagente',
                                size=row['size'] if type(row.get('size')) is int and row['size']>=0 else None)
                    db.execute("INSERT OR IGNORE INTO context_events VALUES(?,?,?)",(key,at,json.dumps(data)))
                    continue
                inserted = db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?)", (key, at, json.dumps(event)))
                if inserted.rowcount:
                    aggregate(db, event)


METRICS = """
<h2>Actividad observada</h2><p>Filtra y agrupa las peticiones y controles. Los tiempos se suman por evento y pueden solaparse. Las cuotas superiores pertenecen a la cuenta completa.</p>
<label>Agrupar por <select id="group"></select></label> <input id="filter" placeholder="Filtrar por nombre o sesión">
<section id="totals"></section>
<script>
const dimensions={project:'Proyecto',profile:'Cuenta',session:'Sesión',technology:'Tecnología',spec:'Especificación',phase:'Fase pendiente',role:'Rol',agent:'Agente',model:'Modelo',effort:'Esfuerzo',parallel:'Simultáneos',check:'Control'}
const group=el('group'),filter=el('filter')
for(const [key,name] of Object.entries(dimensions))group.add(new Option(name,key))
function aggregate(){
 const sums=new Map()
 for(const r of data.events){
  if(!Object.keys(dimensions).some(k=>String(r[k]??'').toLowerCase().includes(filter.value.toLowerCase())))continue
  const key=r[group.value]??'—', a=sums.get(key)||[0,0,0,0,0,0,0,0]
  a[0]+=Number(r.kind==='turn')
  for(const [i,k] of ['input','output','cache','written'].entries())a[i+1]+=r[k]||0
  a[r.kind==='turn'?5:6]+=Math.max(0,r.finish-r.start)
  a[7]+=Number(r.state==='error')
  sums.set(key,a)
 }
 table(el('totals'),[dimensions[group.value],'Peticiones','Entrada','Salida','Lectura caché','Escritura caché','Modelo (s)','Controles (s)','Errores'],Array.from(sums,([key,a])=>[key,...a.slice(0,5),Math.round(a[5]/1000),Math.round(a[6]/1000),a[7]]))
}
group.onchange=filter.oninput=aggregate;aggregate()
const h=document.createElement('h2'),box=document.createElement('section')
h.textContent=data.advice.length?'Recomendaciones para revisar':'Sin indicios suficientes para recomendar cambios'
document.body.append(h,box)
if(data.advice.length)table(box,['Proyecto','Área','Evidencia','Propuesta','Confianza'],data.advice.map(r=>[r.project+' · '+r.spec,r.area,r.evidence,r.suggestion,r.confidence]))
</script>"""


def since(period):
    today = dt.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    return int(today.timestamp()) if period == "today" else int(time.time()) - {"week":7, "month":30}[period]*86400


def trends(rows, window="five"):
    groups = {}
    for r in rows:
        groups.setdefault(r["name"], []).append(r)
    result = []
    for name, group in groups.items():
        last = group[-1]
        resets = 0
        base = None
        for a in group:
            w = a.get(window) or {"p": None}
            if w["p"] is None or not w["reset"]:
                base = None
            elif not base or base[window]["reset"] != w["reset"] or w["p"] < base[window]["p"]:
                if base and base[window]["reset"] <= a["at"]:
                    resets += 1
                base = a
        delta = last["at"]-base["at"] if base else 0
        rate = (last[window]["p"]-base[window]["p"])*3600/delta if delta >= 600 else None
        eta = (100-last[window]["p"])/rate if rate and rate > 0 else None
        values = [(r.get(window) or {}).get("p") for r in group]
        series = values if len(values) <= 16 else [values[i*(len(values)-1)//15] for i in range(16)]
        reason = ("Sin lectura" if values[-1] is None else "Reinicio sin fecha" if not base
                  else "Menos de 10 min comparables" if delta < 600 else "")
        result.append(dict(name=name, series=series, used=values[-1], reason=reason,
                           reset=(last.get(window) or {}).get("reset"), samples=len(group), resets=resets,
                           rate=round(rate, 2) if rate is not None else None,
                           hours=round(eta, 2) if eta is not None else None, at=last["at"]))
    return result


LIMITS = {"turns": 20, "repeat": 4, "coord": 65, "cache": 20, "parallel": 4}


def advise(events, limits):
    groups = {}
    for e in events:
        groups.setdefault((e["project"], e["technology"], e["spec"]), []).append(e)
    findings = []
    for (project, tech, spec), rows in groups.items():
        def add(area, evidence, suggestion, confidence="baja"):
            findings.append(dict(project=project, technology=tech, spec=spec, area=area,
                                 evidence=evidence, suggestion=suggestion, confidence=confidence))

        checks = {}
        for e in rows:
            if e["kind"] == "check" and e["state"] == "OK":
                checks.setdefault((e["session"], e["check"]), []).append(e)
        for (_, name), matches in checks.items():
            seconds = sum(max(0, e["finish"]-e["start"]) for e in matches)/1000
            if len(matches) >= limits["repeat"] and seconds >= 60:
                add("Pruebas", f"{name} · {len(matches)} ejecuciones correctas · {seconds:.0f} s acumulados",
                    "Verifica entradas y alcance antes de agrupar controles. Conserva los obligatorios.")
        turns = [r for r in rows if r["kind"] == "turn"]
        if len(turns) < limits["turns"]:
            continue
        def total(field, subset=turns):
            return sum(r[field] or 0 for r in subset)
        agents = [r for r in turns if r["agent"] != "principal"]
        tokens = total("input")+total("output")
        if agents and tokens:
            share = 100*(1-(total("input", agents)+total("output", agents))/tokens)
            if share >= limits["coord"]:
                add("Coordinación", f"{share:.0f}% de entrada y salida del principal en {len(turns)} peticiones",
                    "Distingue implementación y coordinación antes de reducir los traspasos.")
        reads = total("cache")
        inputs = reads+total("written")+total("input")
        if inputs and all(r["cache"] is not None for r in turns) and 100*reads/inputs < limits["cache"]:
            add("Caché", f"{reads} de {inputs} tokens de entrada reutilizados",
                "Revisa la estabilidad de las instrucciones comunes. Compara modelos equivalentes.", "media")
        high = [r for r in turns if (r["parallel"] or 0) >= limits["parallel"]]
        low = [r for r in turns if r["parallel"] is not None and r["parallel"] < limits["parallel"]]
        if min(len(high), len(low)) >= 10:
            def mean(part):
                return (total("input", part)+total("output", part))/len(part)
            if mean(high) > 1.3*mean(low) and mean(low):
                add("Paralelismo", f"{mean(high):.0f} frente a {mean(low):.0f} tokens por petición · {len(high)} y {len(low)} casos",
                    f"Ensaya menos de {limits['parallel']} agentes sobre trabajo equivalente. La diferencia no prueba causalidad.")
    return findings


def report(db, period, export, window="five"):
    with db:
        history(db, [], int(time.time()))
    rows = [json.loads(r[0]) for r in db.execute("SELECT data FROM history WHERE at>=? ORDER BY at", (since(period),))]
    data = dict(trends=trends(rows, window), accounts=rows)
    if not export:
        return {"trends": data["trends"]}
    dest = folder() / "reports" / (period+"-"+dt.datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    dest.mkdir(parents=True)
    data["events"] = [json.loads(r[0]) for r in db.execute("SELECT data FROM events WHERE at>=? ORDER BY at", (since(period),))]
    data["limits"] = {**LIMITS, **get(db, "limits", {})}
    data["advice"] = advise(data["events"], data["limits"])
    csvfile(dest/"actividad.csv", FIELDS, ([e[k] for k in FIELDS] for e in data["events"]))
    raw = json.dumps(data, ensure_ascii=False)
    (dest/"datos.json").write_text(raw, encoding="utf8")
    csvfile(dest/"cuotas.csv", ["Cuenta", "Fecha local", "5h %", "Semanal %"],
            ([a["name"], dt.datetime.fromtimestamp(a["at"]).isoformat(), a["five"]["p"], a["week"]["p"]] for a in rows))
    (dest/"index.html").write_text(HTML.replace("</html>", METRICS+"</html>").replace("DATA_HERE", raw.replace("<", r"\u003c")), encoding="utf8")
    return {"path": str(dest)}


def csvfile(path, header, rows):
    import csv
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        for row in rows:
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(("=", "+", "-", "@")) else v for v in row])


HTML = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">
<title>AgentForge · Informe local</title>
<style>body{background:#101923;color:#ecf4ff;font:16px system-ui;margin:4% auto;padding:0 4%;max-width:1100px}
h1,h2{letter-spacing:-.03em}strong{color:#55dfc2}select,input{font:inherit;background:#203043;color:white;padding:8px;border:1px solid #678;border-radius:6px}
table{width:100%;text-align:left;border-collapse:collapse}td,th{padding:10px;border-bottom:1px solid #345}canvas{width:100%;background:#162535;border-radius:10px}p{color:#adc1db}section{overflow:auto}</style>
<strong>AGENTFORGE / LOCAL</strong><h1>Consumo de cuotas</h1>
<label>Cuenta <select id="account"></select></label> <span style="color:#55dfc2">● 5 horas</span> <span style="color:#ecb365">● Semanal</span>
<p id="info"></p><canvas id="graph" width="1000" height="280"></canvas><p id="point">Mueve el puntero por la gráfica para consultar una muestra.</p>
<section id="summary"></section><p>Ritmo en puntos porcentuales por hora durante la última ventana observada. La proyección supone ritmo constante sin reinicio. Los huecos entre muestras son desconocidos.</p>
<section id="metrics"></section>
<script>
const data=DATA_HERE, el=id=>document.getElementById(id)
function table(target,cols,rows){
 const t=document.createElement('table')
 for(const [i,row] of [cols,...rows].entries()){
  const tr=t.insertRow()
  for(const v of row){const c=document.createElement(i?'td':'th');c.textContent=v??'—';tr.append(c)}
 }
 target.replaceChildren(t)
}
table(el('summary'),['Cuenta','Muestras','Reinicios 5h observados','Ritmo','Horas hasta agotar'],data.trends.map(t=>[t.name,t.samples,t.resets,t.rate,t.hours]))
const sel=el('account'),g=el('graph'),c=g.getContext('2d')
for(const a of data.trends)sel.add(new Option(a.name,a.name))
function draw(){
 const rows=data.accounts.filter(a=>a.name===sel.value)
 if(!rows.length){el('info').textContent='Sin muestras durante este periodo';return}
 const first=rows[0].at,last=rows.at(-1).at,date=t=>new Date(t*1000).toLocaleString()
 el('info').textContent=date(first)+' – '+date(last)
 c.clearRect(0,0,1000,280);c.font='15px system-ui'
 for(let i=0;i<=100;i+=25){c.fillStyle='#adc1db';c.fillText(i+'%',5,265-i*2.4);c.fillStyle='#32465c';c.fillRect(60,260-i*2.4,920,1)}
 const x=r=>60+920*(r.at-first)/Math.max(1,last-first)
 for(const r of rows)for(const k of ['five','week'])if(r[k].p!=null){
 c.fillStyle=k==='five'?'#55dfc2':'#ecb365';c.fillRect(x(r)-2,258-r[k].p*2.4,5,5)}
 g.onpointermove=e=>{const d=r=>Math.abs(x(r)-e.offsetX*1000/g.clientWidth),r=rows.reduce((a,b)=>d(a)<d(b)?a:b)
 el('point').textContent=date(r.at)+' · 5h '+(r.five.p??'—')+' · Semanal '+(r.week.p??'—')}
}
sel.onchange=draw;draw()
</script></html>"""


def memory(project):
    path = folder() / "knowledge.sqlite"
    if not project or not path.is_file():
        return None
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=1)
    try:
        query = """SELECT data FROM cards WHERE json_extract(data, '$.project') = ?
                   ORDER BY id LIMIT 51"""
        return [dict(id=c["id"], state=c["state"], version=c["version_id"],
                     evidence=len(c.get("evidence") or []))
                for (raw,) in db.execute(query, (project,)) for c in [json.loads(raw)]]
    finally:
        db.close()


def resources():
    path = folder()/"resources.sqlite"
    if not path.is_file():
        return None
    db = sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True, timeout=.25)
    db.row_factory = sqlite3.Row
    try:
        row = db.execute("SELECT * FROM samples ORDER BY at DESC LIMIT 1").fetchone()
        return dict(row) if row else None
    finally:
        db.close()


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    db = connect()
    mode = sys.argv[1]
    if mode == "resources":
        print(json.dumps(resources()))
    elif mode == "memory":
        print(json.dumps(memory(json.load(sys.stdin)["project"])))
    elif mode == "limits":
        limits = {**LIMITS, **get(db, "limits", {})}
        if len(sys.argv)>2:
            key, value = sys.argv[2:]
            if key not in limits or not 1 <= int(value) <= (100 if key in ("coord","cache") else 10000):
                raise ValueError("invalid threshold")
            limits[key] = int(value)
            with db:
                put(db, "limits", limits)
        print(json.dumps(limits))
    elif mode == "events":
        payload=json.load(sys.stdin)
        events=payload["events"]
        if payload.get("root"):
            sys.path.insert(0,str(Path(__file__).resolve().parent))
            from projects import entry, schema
            registry=sqlite3.connect(folder()/"resources.sqlite",timeout=3)
            try:
                schema(registry)
                project=entry(registry,payload["root"])
                if not project["events"]:
                    events=[]
                else:
                    for event in events:
                        event["project"]=project["label"]
            finally:
                registry.close()
        if events:
            save_events(db,events)
        print("{}")
    elif mode in ("stats", "report"):
        opts = {} if len(sys.argv)>2 else json.load(sys.stdin)
        period = sys.argv[2] if len(sys.argv)>2 else opts.get("period", "week")
        print(json.dumps(report(db, period, mode=="report", "week" if mode=="stats" and opts.get("weekly") else "five")))
    elif mode == "settings":
        configure(db, sys.argv[2:])
    elif mode in ("poll", "cache", "retry", "renew", "active", "idle"):
        cfg = settings(db)
        period = cfg.get(mode, cfg["visible"])
        result = quotas(db, "poll" if mode in ("active", "idle") else mode, period)
        print(json.dumps(dict(result, settings=cfg)))
    else:
        raise ValueError("unknown action")


if __name__ == "__main__":
    main()
