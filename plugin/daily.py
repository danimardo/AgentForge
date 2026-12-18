"""Local calendar snapshots. Persist only digests of project and task IDs."""
import datetime as dt
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import time

ID = re.compile(r'^(T\d{2,4}[a-z]?)\b',re.I)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()[:32]


def snapshot(specs):
    result={}
    for spec in specs:
        if spec.get('error'):
            return None
        for phase in spec['phases']:
            for item in phase['items']:
                match=ID.match(item['text'])
                if not match:
                    return None
                key=digest(spec['name']+'\0'+match[1].upper())
                result[key]=bool(item['done'] or result.get(key))
    return result or None


def history(root,midnight):
    path=root/'.local/progreso/history.jsonl'
    if not path.is_file() or not path.resolve().is_relative_to(root):
        return None
    best=None
    with path.open('rb') as file:
        file.seek(max(0,path.stat().st_size-4*1024*1024))
        for line in file:
            try:
                row=json.loads(line.decode('utf-8-sig'))
                stamp=dt.datetime.fromisoformat(row['timestamp']).timestamp()
                if not midnight-86400<=stamp<midnight or best and stamp<=best[0]:
                    continue
                groups={}
                for name,phase in row['phases'].items():
                    ids=phase['completedIds'] or []
                    if not isinstance(ids,list) or len(ids)!=phase['completed']:
                        raise ValueError()
                    if not all(ID.fullmatch(v) for v in ids):
                        raise ValueError()
                    groups[name]={digest(name+'\0'+v.upper()):True for v in ids}
                if sum(map(len,groups.values()))==row['totalCompleted']:
                    best=stamp,groups
            except (ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError):
                continue
    return best


def refine(root,groups,start,end,names):
    # Reconstruct only changes after the last compatible snapshot. Never fetch.
    if __package__:
        from .progress import git,blobs,summarize
    else:
        from progress import git,blobs,summarize
    lines=git(root,'log','--all','--no-renames','--max-count=100',
              '--since=@'+str(int(start)+1),'--until=@'+str(int(end)-1),
              '--format=:%H','--name-only','--','specs/*/tasks.md').decode().splitlines()
    requests={}
    commit=None
    for line in lines:
        if re.fullmatch(r':[0-9a-f]{40,64}',line):
            commit=line[1:]
        match=re.fullmatch(r'specs/([\w.-]+)/tasks\.md',line)
        if commit and match and match[1] in names:
            requests[commit+':'+line]=match[1]
    used=False
    for path,body in blobs(root,requests):
        name=requests[path]
        tasks=snapshot([dict(name=name,**summarize(body))])
        if tasks and sum(tasks.values())>sum(groups.get(name,{}).values()):
            groups[name]=tasks
            used=True
    return used


def baseline(db,project,root,midnight,combined,specs,now,current):
    previous=db.execute('SELECT last,latest FROM days WHERE project=? AND last>=? AND last<? ORDER BY last DESC LIMIT 1',
                        (project,midnight-86400,midnight)).fetchone()
    old=history(root,midnight) if combined else None
    if previous and (not old or previous[0]>=old[0]):
        at,raw=previous
        return json.loads(raw),at,'AgentForge',True
    if old:
        at,groups=old
        import subprocess
        source='progreso.ps1'
        try:
            if refine(root,groups,at,midnight,{s['name'] for s in specs}):
                source+=' + Git'
        except (OSError,ValueError,subprocess.SubprocessError):
            pass
        return {k:v for group in groups.values() for k,v in group.items()},at,source,False
    return current,now,'Primera lectura',True


def measure(root,specs,combined,now=None):
    current=snapshot(specs)
    if not current:
        return None
    root=root.resolve()
    now=time.time() if now is None else now
    midnight=dt.datetime.fromtimestamp(now).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
    project=digest(('shared:' if combined else 'local:')+os.path.normcase(str(root)))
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
            base,at,source,full=baseline(db,project,root,midnight,combined,specs,now,current)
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
