"""Sanitized Playwright reporter protocol, restricted to registered projects."""
from pathlib import Path
import re
import collections
from plugin.projects import entry, schema


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS attempts (
        project TEXT, run TEXT, target TEXT, retry INTEGER, status TEXT, expected TEXT,
        at INTEGER, duration_ms INTEGER, category TEXT, revision TEXT, clean INTEGER, selected INTEGER,
        PRIMARY KEY(project,run,target,retry))""")
    db.execute('CREATE TABLE IF NOT EXISTS selection_review(project TEXT, run TEXT, target TEXT, PRIMARY KEY(project,run,target))')
    db.execute('CREATE INDEX IF NOT EXISTS attempts_time ON attempts(project,at)')


def ingest(db,payload):
    schema(db)
    info=entry(db,Path.cwd())
    if info['state']!='active' or not info['events']:
        raise ValueError('Proyecto sin habilitar')
    setup(db)
    rev=payload['revision']
    if rev is not None and not re.fullmatch(r'[0-9a-f]{40}|[0-9a-f]{64}',rev):
        raise ValueError('Revisión inválida')
    if not re.fullmatch(r'[a-f0-9-]{36}',payload['id']):
        raise ValueError('Sesión inválida')
    selected=payload['total']
    if type(selected)!=int or not 0<=selected<=100000:
        raise ValueError('Total inválido')
    records=[]
    for target,retry,status,expected,at,duration,category in payload['entries']:
        if not (re.fullmatch(r'[0-9a-f]{64}',target)
                and all(type(i)==int and 0<=i<2**53 for i in [retry,at,duration])
                and {status,expected}<={'passed','failed','skipped','timedOut','interrupted'}
                and category in ('timeout','button-name','port','assertion','unknown','none')):
            raise ValueError('Intento inválido')
        records.append((info['label'],payload['id'],target,retry,status,expected,
                        at//1000,duration,category,rev,int(bool(rev) and payload['clean'] is True),selected))
    review=set(payload.get('review',[]))
    with db:
        db.executemany('INSERT OR IGNORE INTO selection_review VALUES(?,?,?)',
                       (r[:3] for r in records if r[2] in review))
        db.executemany('INSERT OR IGNORE INTO attempts VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',records)


def summary(db,label,start,end):
    setup(db)
    result=collections.Counter()
    failed=set()
    for run,target,retry,status,expected,category,clean in db.execute(
            """SELECT run,target,retry,status,expected,category,clean FROM attempts
               WHERE project=? AND at>=? AND at<? ORDER BY run,target,retry""",(label,start,end)):
        result['attempts']+=1
        if status in ('skipped','interrupted'):
            result[status]+=1
        elif status!=expected:
            result['unexpected']+=1
            result[category]+=1
            failed.add((run,target))
        elif status=='passed' and retry and (run,target) in failed:
            result['recovered']+=1
            if clean:
                result['clean_recovery']+=1
            failed.discard((run,target))
    runs,cases,ms=db.execute('''SELECT count(distinct run),count(*),sum(duration_ms)
        FROM attempts JOIN selection_review USING(project,run,target)
        WHERE project=? AND at>=? AND at<? AND status NOT IN ('skipped','interrupted')''',
        (label,start,end)).fetchone()
    if cases:
        result.update(review_runs=runs,review_attempts=cases,review_ms=ms)
    return dict(result)
