"""Local calendar snapshots. Persist only digests of project and task IDs."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def snapshot(specs):
    return {digest(name+'\0'+key):done for name,items in specs.items() for key,done in items.items()}


def baseline(db,project,midnight,now,current):
    previous=db.execute('SELECT last,latest FROM days WHERE project=? AND last>=? AND last<? ORDER BY last DESC LIMIT 1',
                        (project,midnight-86400,midnight)).fetchone()
    if previous:
        return json.loads(previous[1]),previous[0],'AgentForge',True
    return current,now,'Primera lectura',True


def measure(root,specs,now=None):
    current=snapshot(specs)
    if not current:
        return None
    root=root.resolve()
    now=time.time() if now is None else now
    midnight=dt.datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
    project=digest('local:'+os.path.normcase(str(root)))
    folder=Path(os.environ.get('LOCALAPPDATA',Path.home()/'.local/share'))/'AgentForge'
    folder.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(folder/'daily.sqlite',timeout=3)
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS days(project TEXT,day INTEGER,base TEXT,
            anchor REAL,source TEXT,full INTEGER,last REAL,latest TEXT,PRIMARY KEY(project,day))""")
        db.execute("BEGIN IMMEDIATE")
        row=db.execute('SELECT base,anchor,source,full FROM days WHERE project=? AND day=?',
                       (project,midnight)).fetchone()
        if row:
            raw,at,source,full=row
            base=json.loads(raw)
            db.execute('UPDATE days SET last=?,latest=? WHERE project=? AND day=? AND last<?',
                       (now,json.dumps(current),project,midnight,now))
        else:
            base,at,source,full=baseline(db,project,midnight,now,current)
            db.execute('INSERT INTO days VALUES(?,?,?,?,?,?,?,?)',
                       (project,midnight,json.dumps(base),at,source,full,now,json.dumps(current)))
        db.commit()
    finally:
        db.close()
    done=sum(1 for k,v in current.items() if v and not base.get(k))
    partial=source=='Primera lectura' and at-midnight>60
    return dict(done=None if partial and done==0 else done,
                estimated=abs(at-midnight)>60, partial=partial,
                anchor=time.strftime('%d/%m %H:%M',time.localtime(at)),source=source,
                reopened=sum(1 for k,v in current.items() if not v and base.get(k)),
                added=len(current.keys()-base.keys()) if full else None)
