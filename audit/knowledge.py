"""Memoria local de AgentForge. Las cifras de diferentes instrumentos no se suman."""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import time
from urllib.request import Request, urlopen

from audit.lab import confirm
from plugin.monitor import folder

ROOT = Path(__file__).resolve().parents[1]
FLOW = {
    "observación": ["hipótesis"], "hipótesis": ["candidato"],
    "candidato": ["experimental"], "experimental": ["validado", "refutado"],
    "validado": ["aprobado", "refutado"], "aprobado": ["obsoleto", "refutado"],
    "obsoleto": ["hipótesis"], "refutado": ["hipótesis"]
}
DIMENSIONS = ("project", "tech", "phase", "role", "provider", "model", "effort", "version")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def signature(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def database():
    db = sqlite3.connect(folder()/"knowledge.sqlite")
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS cuts(id TEXT PRIMARY KEY, source TEXT, at INTEGER, data TEXT);
    CREATE TABLE IF NOT EXISTS revisions(id TEXT, version INTEGER, data TEXT,
                                        PRIMARY KEY(id, version));
    CREATE TABLE IF NOT EXISTS cards(id TEXT PRIMARY KEY, data TEXT);
    CREATE TABLE IF NOT EXISTS watch(name TEXT PRIMARY KEY, etag TEXT, version TEXT, at INTEGER);
    """)
    return db


def archive(db, source, data):
    key = signature([source, data])
    db.execute("INSERT OR IGNORE INTO cuts VALUES(?,?,?,?)", (key, source, time.time_ns(), encode(data)))
    return key


def snapshot(b, inventory):
    period = b["period"]
    if period["n"] != period["unique_keys"]:
        raise ValueError("Peticiones duplicadas. Revisar la fuente antes de consolidar")
    by_package = {}
    for package in sorted({i["package"] for i in inventory}):
        rows = [i for i in inventory if i["package"] == package]
        by_package[package] = {key: sum(bool(i.get(key)) for i in rows)
                               for key in ("three","four","headless","hook","shared","runs")}
        by_package[package]["files"] = len(rows)
    coverage = b["coverage"]
    return dict(period=period, roles=b["roles"], coverage=coverage, concurrent_seconds=b["overlap_s"],
                sql_agents=b["sql_agents"], snapshot_delta=b["latest"]-b["sql_agents"],
                inflated=b["naive"], inventory=by_package, fingerprint=signature(inventory),
                missing=[k for k in ("tasks","outcomes","parents","commits","durations")
                         if coverage[k] < coverage["runs"]],
                cargo={v:b[v]["stats"] for v in ("v1","v2") if v in b})


def readonly(path):
    return sqlite3.connect(path.resolve().as_uri()+"?mode=ro", uri=True)


def panel(db):
    path = folder()/"monitor.sqlite"
    if not path.exists():
        return None
    conn = readonly(path)
    try:
        # Keep each observed series separate. Never merge with the baseline.
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='events'").fetchone():
            return None
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name='daily'").fetchone():
            values = [[json.loads(k),json.loads(data)] for k,data in conn.execute("SELECT k,data FROM daily ORDER BY k")]
            return archive(db, "panel/daily", values) if values else None
        groups = {}
        for (raw,) in conn.execute("SELECT data FROM events ORDER BY at,id"):
            r = json.loads(raw)
            key = tuple(r.get(k) for k in ("project","technology","role","model","effort","kind","parallel"))
            g = groups.setdefault(key, Counter())
            g["events"] += 1
            g["sum_ms"] += max(0, r["finish"]-r["start"])
            for k in ("input","output","cache","written"):
                if r.get(k) is not None:
                    g[k] += r[k]
                    g[k+"_observed"] += 1
            if r.get("state") == "error":
                g["errors"] += 1
            g["first"] = min(g.get("first", r["start"]), r["start"])
            g["last"] = max(g["last"], r["finish"])
        if groups:
            return archive(db, "panel", [[key, value] for key,value in groups.items()])
    finally:
        conn.close()


def parse(path):
    header, body = path.read_text(encoding="utf-8-sig").split("\n", 1)
    if not header.startswith("<!-- ") or not header.endswith(" -->"):
        raise ValueError(path.name)
    card = json.loads(header[5:-4])
    if card["state"] not in FLOW or not re.fullmatch(r"AF-[A-Z0-9-]+",card["id"]):
        raise ValueError("Identificador o estado incorrecto")
    if not body.strip() or not card["evidence"] or card["version_id"] < 1:
        raise ValueError("Falta texto, evidencia o versión")
    card["body"] = body.strip()
    return card


def markdown(card):
    fields = card.copy()
    body = fields.pop("body")
    return "<!-- "+encode(fields)+" -->\n"+body+"\n"


def index(db):
    seen = set()
    db.execute("DELETE FROM cards")
    for base in (ROOT/"knowledge",folder()/"private"):
        for path in sorted(base.rglob("AF-*.md")):
            card = parse(path)
            key = card["id"]
            if key in seen or key!=path.stem:
                raise ValueError("Identificador duplicado o nombre incompatible "+key)
            seen.add(key)
            if base!=ROOT/"knowledge" and not card.get("project"):
                raise ValueError("La ficha privada requiere un proyecto")
            raw = encode(card)
            prev = db.execute("SELECT * FROM revisions WHERE id=? ORDER BY version DESC LIMIT 1",(key,)).fetchone()
            if prev and raw!=prev["data"] and card["version_id"]<=prev["version"]:
                raise ValueError("Incrementa la versión de "+key)
            db.execute("INSERT OR IGNORE INTO revisions VALUES(?,?,?)",(key,card["version_id"],raw))
            db.execute("INSERT INTO cards VALUES(?,?)",(key,raw))
    return len(seen)


def select(db, filters, query="", budget=1500, research=False, skip=()):
    """Bound serialized UTF-8 bytes, not a provider-specific token estimate."""
    terms = set(re.findall(r"\w+",query.casefold()))
    candidates = []
    for (raw,) in db.execute("SELECT data FROM cards ORDER BY id"):
        c = json.loads(raw)
        if c["state"] in ("obsoleto","refutado") or (not research and c["state"]!="aprobado"):
            continue
        if any(c.get(k) and c[k].casefold()!=str(filters.get(k) or "").casefold() for k in DIMENSIONS):
            continue
        words = set(re.findall(r"\w+", (c["body"]+" "+" ".join(c["tags"])).casefold()))
        if terms and not terms & words:
            continue
        score = len(terms & words)*10 + sum(bool(c.get(k)) for k in DIMENSIONS)
        candidates.append((-score,c["id"],c))
    conflicts = set()
    matched = {i for _,i,_ in candidates}
    for _,i,c in candidates:
        for j in c.get("conflicts",[]):
            if j in matched:
                conflicts.update((i,j))
    lines = []
    if conflicts:
        lines.append("Revisión necesaria · "+", ".join(sorted(conflicts)))
    if len(("\n".join(lines)+"\n").encode()) > budget:
        return ""
    seen = set()
    for _,i,c in sorted(candidates):
        if i in conflicts or i in skip or c["body"] in seen:
            continue
        text = f"{i} v{c['version_id']} [{c['state']}] {c['body']}"
        if len(("\n".join(lines+[text])+"\n").encode()) <= budget:
            lines.append(text)
            seen.add(c["body"])
    return "\n".join(lines)


def transition(db, path, state, evidence):
    card = parse(path)
    if state not in FLOW[card["state"]]+["obsoleto"] or state==card["state"]:
        raise ValueError("Transición no permitida")
    if state=="validado" and not evidence.startswith("ensayo:"):
        raise ValueError("Se necesita una referencia de ensayo revisado")
    updated = dict(card, state=state, version_id=card["version_id"]+1,
                   evidence=card["evidence"]+[evidence])
    print(markdown(updated))
    confirm("Cambiar la ficha "+card["id"])
    if parse(path)!=card:
        raise ValueError("La ficha cambió durante la revisión")
    temp = path.with_suffix(".pending")
    with temp.open("x", encoding="utf8") as f:
        f.write(markdown(updated))
    temp.replace(path)
    index(db)


def pilot(db, source, project):
    from audit.baseline import inventory, telemetry, cargo
    data = telemetry(project/".local")
    for v, file in (("v1","ejecuciones.csv"),("v2","ejecuciones-v2.csv")):
        data[v] = cargo(project/".local/arnes"/file)
    result = snapshot(data, inventory(source))
    documents = project/"docs/arnes"
    if not documents.is_dir():
        raise ValueError("No se encontró docs/arnes")
    result["docs"] = {}
    for path in sorted(documents.rglob("*.md")):
        raw = path.read_bytes()
        result["docs"][path.relative_to(documents).as_posix()] = hashlib.sha256(raw).hexdigest()
    result["git"] = subprocess.check_output(["git","-C",str(project),"rev-parse","HEAD"], text=True).strip()
    result["specs"] = sum(1 for _ in (project/"specs").glob("*/tasks.md"))
    cut = archive(db, project.name, result)
    print("Corte", cut, "· Panel", panel(db) or "sin eventos")
    print("Cobertura", result["coverage"], "· Distancia entre instrumentos",result["snapshot_delta"])
    base = folder()/"private"/signature(project.name)[:12]
    base.mkdir(exist_ok=True, parents=True)
    total = result["cargo"]["v2"]["total"]
    notes = [
        ("MEDICION", "observación", ["tokens","coordinación"],
         f"Hay {result['period']['n']} peticiones únicas. La suma de acumulados de agentes daría {result['inflated']} frente a {result['sql_agents']} en SQL. No sumar cortes."),
        ("TRAZA","observación",["agentes","calidad"],
         "Cobertura de ejecuciones incompleta para "+", ".join(result["missing"])+". No deducir ahorro causal."),
        ("CARGO","hipótesis",["rust","pruebas","cargo"],
         f"En {total['n']} controles v2 hay {total['wait']} s de espera acumulada. Ensayar lotes independientes con invalidación por cambios y controles de cierre obligatorios.")
    ]
    for suffix,state,tags,body in notes:
        if suffix=="TRAZA" and not result["missing"]:
            continue
        key = "AF-"+signature(project.name)[:8].upper()+"-"+suffix
        path = base/(key+".md")
        if not path.exists():
            card = dict(id=key, project=project.name, state=state, tags=tags, version_id=1,
                        evidence=["cut:"+cut],body=body)
            path.write_text(markdown(card),encoding="utf8")
    index(db)


REPOS = {"speckit":"github/spec-kit", "claude":"anthropics/claude-code",
         "codex":"openai/codex","ccam":"jhyunwoo/ccam","tauri":"tauri-apps/tauri",
         "wails":"wailsapp/wails","sveltekit":"sveltejs/kit","playwright":"microsoft/playwright",
         "webdriverio":"webdriverio/webdriverio","selenium":"SeleniumHQ/selenium","capacitor":"ionic-team/capacitor"}


def watch(db, names):
    from urllib.error import HTTPError
    for name in names:
        url = "https://api.github.com/repos/"+REPOS[name]+"/releases/latest"
        old = db.execute("SELECT * FROM watch WHERE name=?",(name,)).fetchone()
        req = Request(url,headers={"User-Agent":"AgentForge-local"})
        if old and old["etag"]:
            req.add_header("If-None-Match",old["etag"])
        try:
            with urlopen(req,timeout=8) as response:
                info = json.load(response)
                version = info["tag_name"]
                changed = not old or old["version"]!=version
                if changed:
                    archive(db,"watch/"+name,dict(tag=version,url=info["html_url"],published=info["published_at"]))
                db.execute("INSERT OR REPLACE INTO watch VALUES(?,?,?,?)",
                           (name,response.headers.get("ETag"),version,int(time.time())))
                print(name,version,"revisar compatibilidad" if changed else "sin cambio",info["html_url"])
        except HTTPError as exc:
            if exc.code==304:
                db.execute("UPDATE watch SET at=? WHERE name=?",(int(time.time()),name))
                print(name,"sin cambio")
            else:
                print(name,"sin comprobar",exc.code)
        except (OSError,ValueError,KeyError):
            print(name,"sin comprobar")


def ingest(db, report):
    """Import a selected local report as hypotheses, never as commands."""
    data = json.loads(report.read_text(encoding="utf-8-sig"))
    from plugin.monitor import advise, LIMITS
    limits = {**LIMITS, **data.get("limits", {})}
    count = 0
    for row in advise(data["events"], limits):
        if not row.get("project"):
            continue
        evidence = archive(db,"recommendation",row)
        # One candidate per project, technology, spec and area.
        key = "AF-"+signature([row[k] for k in ("project","technology","spec","area")])[:16].upper()
        base = folder()/"private"/signature(row["project"])[:12]
        base.mkdir(parents=True,exist_ok=True)
        path = base/(key+".md")
        if not path.exists():
            card = dict(id=key,state="hipótesis",tags=[row["area"]],version_id=1,
                        project=row["project"],evidence=["cut:"+evidence],
                        body=row["suggestion"],confidence=row["confidence"])
            if row["technology"] not in (None,"—"):
                card["tech"]=row["technology"]
            path.write_text(markdown(card),encoding="utf8")
            count += 1
    index(db)
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    ops = parser.add_subparsers(dest="action",required=True)
    p = ops.add_parser("pilot")
    p.add_argument("--project",type=Path,default=Path(r"Z:\LexVox"))
    p.add_argument("--library",type=Path,default=Path(r"S:\Manuales\Spec Kit"))
    ops.add_parser("index")
    ops.add_parser("overhead")
    ops.add_parser("panel")
    ops.add_parser("ingest").add_argument("report",type=Path)
    p = ops.add_parser("watch")
    p.add_argument("names",nargs="+",choices=list(REPOS))
    p = ops.add_parser("cuts")
    p.add_argument("--id")
    p = ops.add_parser("review")
    p.add_argument("file",type=Path)
    p.add_argument("state",choices=list(FLOW))
    p.add_argument("evidence")
    p = ops.add_parser("ask")
    p.add_argument("query",nargs="?",default="")
    for key in DIMENSIONS:
        p.add_argument("--"+key)
    p.add_argument("--bytes",type=int,default=1500)
    p.add_argument("--research",action="store_true")
    p.add_argument("--skip",nargs="*",default=[])
    a = parser.parse_args()
    db = database()
    try:
        with db:
            if a.action=="index":
                print(index(db),"fichas")
            elif a.action=="overhead":
                if db.execute("SELECT 1 FROM sqlite_master WHERE name='overhead'").fetchone():
                    for row in db.execute("SELECT * FROM overhead ORDER BY day DESC"):
                        print(row["day"],row["calls"],"consultas",round(row["ns"]/1e6,2),"ms",row["bytes"],"bytes")
            elif a.action=="ask":
                begin=time.perf_counter_ns()
                index(db)
                text = select(db,vars(a),a.query,a.bytes,a.research,a.skip)
                db.execute("CREATE TABLE IF NOT EXISTS overhead(day TEXT PRIMARY KEY, calls INTEGER, ns INTEGER, bytes INTEGER)")
                db.execute("""INSERT INTO overhead VALUES(?,1,?,?) ON CONFLICT(day) DO UPDATE SET
                    calls=calls+1, ns=ns+excluded.ns, bytes=bytes+excluded.bytes""",
                    (dt.date.today().isoformat(),time.perf_counter_ns()-begin,len(text.encode())))
                if text:
                    print(text)
            elif a.action=="pilot":
                pilot(db,a.library,a.project)
            elif a.action=="ingest":
                print(ingest(db,a.report),"hipótesis nuevas")
            elif a.action=="panel":
                print(panel(db) or "Sin eventos")
            elif a.action=="watch":
                watch(db,a.names)
            elif a.action=="review":
                path = a.file.resolve(strict=True)
                if not any(path.is_relative_to(r.resolve()) for r in (ROOT/"knowledge",folder()/"private")):
                    parser.error("Ficha fuera de la biblioteca")
                index(db)
                transition(db,path,a.state,a.evidence)
            elif a.action=="cuts":
                for row in db.execute("SELECT * FROM cuts ORDER BY at DESC"):
                    if not a.id or row["id"]==a.id:
                        print(row["source"],row["id"],dt.datetime.fromtimestamp(row["at"]/1e9))
                        if a.id:
                            print(row["data"])
    finally:
        db.close()


if __name__=="__main__":
    main()
