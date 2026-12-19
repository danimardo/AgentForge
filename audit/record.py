"""Emisor 006 para un coordinador. Un registro privado por sesión o piloto."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3
import time
import uuid

from audit.trace import validate
from plugin.monitor import folder


def now():
    return time.time_ns()//1_000_000


def journal(name):
    import re
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}",name):
        raise ValueError("Nombre de piloto inválido")
    directory = folder()/"traces"
    directory.mkdir(exist_ok=True)
    return directory/("trace-"+name+".sqlite")


def connect(path):
    db = sqlite3.connect(path,timeout=5)
    db.execute("CREATE TABLE IF NOT EXISTS events(kind TEXT,id TEXT,data TEXT,PRIMARY KEY(kind,id))")
    return db


def emit(path,event):
    validate(event)
    data = json.dumps(event,sort_keys=True)
    db = connect(path)
    try:
        with db:
            db.execute("INSERT OR IGNORE INTO events VALUES(?,?,?)",(event["kind"],event["id"],data))
            old = db.execute("SELECT data FROM events WHERE kind=? AND id=?",
                             (event["kind"],event["id"])).fetchone()[0]
            if old!=data:
                raise ValueError("El evento ya existe con datos diferentes")
    finally:
        db.close()


def read(path):
    db = sqlite3.connect(path.resolve(strict=True).as_uri()+"?mode=ro",uri=True)
    try:
        return [json.loads(r[0]) for r in db.execute("SELECT data FROM events ORDER BY rowid")]
    finally:
        db.close()


@contextmanager
def control(path,attempt,name,run=None):
    """El llamador asigna pass solo cuando se conoce el resultado final."""
    result = {"result":"unknown"}
    start = now()
    try:
        yield result
    except Exception:
        result["result"]="fail"
        raise
    finally:
        emit(path,dict(kind="check",id=uuid.uuid4().hex,attempt=attempt,name=name,
                       run=run,start=start,end=now(),result=result["result"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("journal")
    ops = parser.add_subparsers(dest="action",required=True)
    p = ops.add_parser("begin")
    for arg in ("project","spec","task","base"):
        p.add_argument(arg)
    p.add_argument("number",type=int)
    p.add_argument("required",nargs="+")
    from audit.models import KINDS, LEVELS, RISKS
    p.add_argument('--technology')
    p.add_argument('--work',choices=KINDS)
    p.add_argument('--difficulty',choices=LEVELS)
    p.add_argument('--risk',choices=RISKS)
    p = ops.add_parser("link")
    p.add_argument("attempt")
    p.add_argument("run")
    p.add_argument("--parent")
    p = ops.add_parser("check")
    p.add_argument("attempt")
    p.add_argument("name")
    p.add_argument("start",type=int)
    p.add_argument("end",type=int)
    p.add_argument("result",choices=["pass","fail","unknown"])
    p.add_argument("--run")
    p.add_argument("--id")
    p = ops.add_parser("close")
    p.add_argument("attempt")
    p.add_argument("result",choices=["aceptado","devuelto","rechazado"])
    ops.add_parser("path")
    p.add_argument('--rework',type=int)
    args = vars(parser.parse_args())
    path = journal(args.pop("journal"))
    action = args.pop("action")
    if action=="path":
        print(path)
        return
    if action=="begin":
        event = dict(kind="attempt",id=uuid.uuid4().hex,start=now(),**args)
    elif action=="link":
        event = dict(kind="link",id=args.pop("run"),**args)
    elif action=="close":
        event = dict(kind="decision",id=args.pop("attempt"),end=now(),**args)
    else:
        event = dict(kind="check",id=args.pop("id") or uuid.uuid4().hex,**args)
    emit(path,event)
    print(event["id"])


if __name__=="__main__":
    main()
