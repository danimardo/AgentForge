"""Read-only Cargo guard adapter. Times in local civil time converted to epoch."""
import bisect
import collections
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from plugin.monitor import folder


def connect():
    db = sqlite3.connect(folder()/'resources.sqlite', timeout=4)
    db.row_factory = sqlite3.Row
    db.executescript("""
    PRAGMA journal_mode=WAL;
    CREATE TABLE IF NOT EXISTS projects(root TEXT PRIMARY KEY, label TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, project TEXT, at INT, phase TEXT,
      spec TEXT, family TEXT, fingerprint TEXT, wait INT, duration INT, compile INT, code INT);
    CREATE INDEX IF NOT EXISTS runs_at ON runs(project,at);
    CREATE TABLE IF NOT EXISTS samples(at REAL PRIMARY KEY, cpu REAL, ram REAL, io REAL,
      cargo INT, rust INT, own REAL, mb REAL, interval INT);
    """)
    return db


def register(db, root):
    from plugin.projects import schema, entry
    schema(db)
    return entry(db, root, 'init')


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def parse(line, project):
    stamp, slot, branch, phase, tail = line.split(',', 4)
    command, wait, duration, comp, rest, blocks, code = tail.rsplit(',', 6)
    if phase not in ('bucle','verificacion','rojo') or slot not in ('a','b','c'):
        raise ValueError()
    at = int(dt.datetime.strptime(stamp,'%Y-%m-%dT%H:%M:%S').timestamp())
    if not command or len(command)>120 or '\x00' in command:
        raise ValueError()
    wait, duration, code = int(wait), int(duration), int(code)
    comp = int(comp) if comp else None
    if not (0 <= wait <= 86400 and 0 <= duration <= 604800 and abs(code)<2**32):
        raise ValueError()
    if comp is not None and not 0 <= comp <= duration+1:
        comp = None
    pattern = re.search(r'\b(nextest|clippy|check|build|test|fmt|playwright)\b',command.lower())
    family = pattern[1] if pattern else 'otra'
    spec = re.match(r'^(\d{3,5})-',branch)
    return (digest(project+'\0'+line),project,at,phase,spec[1] if spec else '—',
            family,digest(branch+'\0'+command),wait,duration,comp,code)


def source_path(root,label):
    if label=='Documentalia':
        return Path(root)/'.local/verification/runs.jsonl'
    return Path(root)/'.local/arnes/ejecuciones-v2.csv'


def ingest_benchmarks(db,path,label):
    """Import completed gates only. Never copy descriptions, output or command arguments."""
    records = []
    rejected = 0
    with path.open(encoding='utf-8-sig',errors='replace') as stream:
        for line in stream:
            if not line.endswith('\n'):
                continue
            try:
                entry=json.loads(line)
                if not isinstance(entry,dict) or entry.get('result') not in ('PASA','FALLA'):
                    continue
                args=entry.get('command','').split()
                if args[:2]!=['node','scripts/benchmark.mjs'] or not set(args[2:]) <= {'--skip-install','--quick-e2e'}:
                    continue
                stamp=dt.datetime.fromisoformat(entry['date'])
                duration=round(entry['seconds'])
                wait=round(entry.get('waitSeconds',0))
                identifier=entry['id']
                if (not isinstance(identifier,str) or not identifier or stamp.tzinfo is None
                        or not 0<=duration<=604800 or not 0<=wait<=86400):
                    raise ValueError()
                key=digest(label+'|benchmark|'+identifier)
                fingerprint=digest('benchmark|'+' '.join(sorted(args[2:])))
                records.append((key,label,int(stamp.timestamp()),'verificacion','—','benchmark',
                                fingerprint,wait,duration,None,int(entry['result']=='FALLA')))
            except (KeyError,AttributeError,TypeError,ValueError,OverflowError,OSError):
                rejected+=1
    with db:
        n=db.executemany('INSERT OR IGNORE INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',records).rowcount
    return dict(status='ok',imported=n,rejected=rejected)


def ingest(db, root, label):
    path = source_path(root,label)
    if not path.is_file() or not path.resolve().is_relative_to(Path(root).resolve()):
        return dict(status='sin registro')
    if path.suffix=='.jsonl':
        return ingest_benchmarks(db,path,label)
    rows, bad = [], 0
    with path.open(encoding='utf-8-sig',errors='replace') as stream:
        if not stream.readline().startswith('inicio,slot,rama,fase,orden,espera_s,duracion_s,'):
            return dict(status='formato desconocido')
        for line in stream:
            if not line.endswith('\n'):
                continue
            try:
                rows.append(parse(line.rstrip('\r\n'),label))
            except (ValueError, OverflowError, OSError):
                bad += 1
    with db:
        n = db.executemany("INSERT OR IGNORE INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)",rows).rowcount
    return dict(status='ok', imported=n, rejected=bad)


def union(intervals):
    end = total = 0
    for a,b in sorted(intervals):
        total += max(0,b-max(end,a))
        end = max(end,b)
    return total


def classify(rows, samples):
    times = [s['at'] for s in samples]
    counts = collections.Counter()
    seen = set()
    for r in rows:
        counts['runs'] += 1
        counts['waited'] += int(r['wait']>0)
        counts['wait'] += r['wait']
        counts['duration'] += r['duration']
        counts['compile'] += r['compile'] or 0
        counts['known'] += int(r['compile'] is not None)
        counts[r['phase']] += 1
        if r['phase']!='verificacion':
            continue
        fail = r['code'] != 0
        counts['failed'] += int(fail)
        key = r['fingerprint']
        if key in seen:
            counts['after_error'] += 1
            counts['later_ok'] += int(not fail)
        if fail:
            seen.add(key)
        else:
            seen.discard(key)
        # Require ≥80% coverage of the execution, not just one high reading.
        a,b = r['at'],r['at']+r['duration']
        if b-a < 10:
            continue
        # Allow scheduling jitter for the nominal 10 s cadence, never bridge long gaps.
        valid=[]
        last=a
        for s in samples[bisect.bisect_right(times,a):bisect.bisect_right(times,b)]:
            if s['cpu'] is not None and 0<s['interval']<=11:
                valid.append((max(last,s['at']-s['interval']),s['at'],s['cpu']))
            last=s['at']
        covered = sum(y-x for x,y,_ in valid)
        if len(valid)<2 or covered < .8*(b-a):
            continue
        group = 'high' if sum((y-x)*v for x,y,v in valid)/covered>=90 else 'other'
        counts[group] += 1
        counts[group+'_fail'] += int(fail)
    counts['waiting_clock'] = union((r['at']-r['wait'],r['at']) for r in rows)
    return dict(counts)


def activity(label, start, end):
    path = folder()/'monitor.sqlite'
    if not path.exists():
        return {}
    db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True,timeout=.25)
    groups = {}
    try:
        for raw, in db.execute('SELECT data FROM events WHERE at>=? AND at<?',(start,end)):
            e = json.loads(raw)
            if e.get('project')!=label or e.get('kind')!='turn':
                continue
            role = 'principal' if e.get('agent')=='principal' else 'agentes'
            g = groups.setdefault(role,collections.Counter())
            g['calls']+=1
            for key in ('input','output','cache','written'):
                if e.get(key) is not None:
                    g[key]+=e[key]
                    g[key+'_n']+=1
            g['ms']+=max(0,e['finish']-e['start'])
    except (sqlite3.Error, ValueError, TypeError, KeyError):
        return {}
    finally:
        db.close()
    return groups


def failure_cost(rows):
    """Match only completed verifications with the same branch and command digest."""
    groups = {}
    pending = collections.Counter()
    for r in sorted(rows,key=lambda r:r['at']+r['duration']):
        if r['phase']!='verificacion':
            continue
        key = (r['family'], r['fingerprint'])
        group = groups.setdefault(r['family'],dict(total=0,failed=0,seconds=0,wait=0,repeated=0,recovered=0))
        group['total'] += 1
        if r['code']:
            group['failed'] += 1
            group['seconds'] += r['duration']
            group['wait'] += r['wait']
            group['repeated'] += int(pending[key]>0)
            pending[key] += 1
        else:
            group['recovered'] += pending.pop(key,0)
    return {k:v for k,v in sorted(groups.items(),key=lambda item:-item[1]['seconds']) if v['failed']}


def report(db, start, end):
    points = [dict(s) for s in db.execute('SELECT * FROM samples WHERE at>=? AND at<? ORDER BY at',(start,end))]
    projects = {}
    for label, in db.execute('SELECT label FROM projects ORDER BY label'):
        rows = list(db.execute('SELECT * FROM runs WHERE project=? AND at>=? AND at<? ORDER BY at',
                               (label,start,end)))
        stats = classify(rows,points)
        stats['failure_cost'] = failure_cost(rows)
        stats['tokens'] = activity(label,start,end)
        stats['recent'] = [dict(spec=r['spec'],at=r['at'],phase=r['phase'],family=r['family'],
                            code=r['code'],wait=r['wait'],duration=r['duration']) for r in rows[-12:][::-1]]
        projects[label]=stats
    return dict(start=start,end=end,projects=projects,latest=points[-1] if points else None,
                series=points[-90:],mode='observación',samples=len(points))
