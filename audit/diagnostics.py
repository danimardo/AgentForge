"""Read-only project analysis. No test execution or network requests."""
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import time
from audit import resources as res, attempts, teams, models
from plugin.monitor import folder

WINDOWS={'30m':1800,'2h':7200,'24h':86400,'7d':604800,'30d':2592000}
RULES=[
    ('accesibilidad: button-name',r'\bbutton-name\b'),
    ('puerto ocupado',r'EADDRINUSE|address already in use'),
    ('navegador no instalado',r'Executable doesn.t exist'),
    ('conexión rechazada',r'ERR_CONNECTION_REFUSED'),
    ('tiempo agotado',r'\b(?:timed out|timeout)\b'),
    ('aserción',r'Error: expect\(|AssertionError'),
]


def errors(root,start,end):
    """Only conventional locations. Never persist paths, original messages or screenshots."""
    base=Path(root).resolve()
    dirs=[base]
    for rel in ('.claude/worktrees','.local/worktrees'):
        group=base/rel
        if group.is_dir() and group.resolve()==group:
            dirs.extend(p for p in group.iterdir() if p.is_dir() and p.resolve()==p)
    for work in dirs[:101]:
        results=work/'test-results'
        if not results.is_dir() or results.resolve()!=results:
            continue
        for item in results.iterdir():
            path=item/'error-context.md'
            if not path.is_file() or path.resolve()!=path:
                continue
            at=int(path.stat().st_mtime)
            if not start<=at<end:
                continue
            with path.open('rb') as f:
                header=f.read(4096).decode('utf8','replace')
            details=header.partition('# Error details')[2].split('\n#',1)[0].split(chr(96)*3,2)
            text=details[1] if len(details)>1 else details[0]
            category=next((k for k,pattern in RULES if re.search(pattern,text,re.I)),'sin clasificar')
            test=re.search(r'^- Location: (.+)$',header,re.M)
            fingerprint=res.digest((test[1].strip() if test else item.name)+'|'+category)[:16]
            yield at,category,fingerprint


def attach(artifacts,rows):
    counts=Counter()
    seen=set()
    for at,kind,fp in artifacts:
        matches=[r for r in rows if r['family']=='playwright' and r['code'] and
                 r['at']<=at<=r['at']+r['duration']+1]
        if len(matches)==1:
            counts[kind]+=1
            seen.add((matches[0]['id'],fp))
    return {'contexts':dict(counts),'signatures':len(seen)}


def summarize(db,rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r['family']].append(r)
    result={}
    for key,items in groups.items():
        stats=res.classify(items,[])
        for r in items:
            if r['duration']<10:
                continue
            points=list(db.execute('SELECT at,cpu,interval FROM samples WHERE at>? AND at<=? ORDER BY at',
                                   (r['at'],r['at']+r['duration'])))
            measurement=res.classify([r],points)
            for k in ('high','other','high_fail','other_fail'):
                stats[k]=stats.get(k,0)+measurement.get(k,0)
        stats['unknown']=len(items)-stats.get('high',0)-stats.get('other',0)
        result[key]=stats
    return result


def review(db,root,project,start,end):
    rows=list(db.execute("""SELECT * FROM runs WHERE project=? AND phase='verificacion'
                          AND at>=? AND at<? ORDER BY at,id""",(project,start,end)))
    data=dict(start=start,end=end,runs=len(rows),failed=sum(r['code']!=0 for r in rows),
              scripts=models.scripts(rows),families=summarize(db,rows),tests=attempts.summary(db,project,start,end),notes=[])
    if not rows:
        data['notes'].append('Sin verificaciones registradas en el periodo.')
        return data
    pw=data['families'].get('playwright',{})
    if pw.get('failed'):
        try:
            data.update(attach(errors(root,start,end),rows))
        except OSError:
            data['notes'].append('No se pudieron leer todos los contextos locales.')
        if pw.get('other_fail'):
            data['notes'].append('Hay fallos de Playwright con CPU media inferior al 90 %. Revisar aserciones y filtros antes de atribuirlos a la carga.')
        if not data.get('contexts'):
            data['notes'].append('Sin contexto de error asociable a Playwright. El código de salida no determina la causa.')
    for family,stats in data['families'].items():
        if stats['wait']>max(60,stats['duration']):
            data['notes'].append(f"{family} acumula más espera que ejecución. Revisar la cola.")
    return data


def observation(label,data):
    """At most one private observation per project and local date."""
    from audit import knowledge as k
    family=data['families'].get('playwright')
    selection=data.get('tests',{}).get('review_attempts',0)
    if not selection and not (family and family.get('failed')):
        return
    day=datetime.fromtimestamp(data['end']).strftime('%Y%m%d')
    key=k.signature(label)[:12]
    name='AF-'+key.upper()+'-PW-'+day
    base=folder()/'private'/key
    base.mkdir(exist_ok=True,parents=True)
    path=base/(name+'.md')
    db=k.database()
    try:
        if not path.exists():
            family=family or dict(failed=0,runs=0,unknown=0)
            counts=f"{family['failed']} de {family['runs']} órdenes de Playwright con error"
            body=(f"Últimas 24 h hasta {datetime.fromtimestamp(data['end']):%d/%m/%Y %H:%M}. {counts}. "
                  f"{family.get('other_fail',0)} errores con CPU media inferior al 90 %. "
                  f"{family['unknown']} órdenes sin cobertura suficiente. Revisar causas por prueba, sin asumir saturación.")
            if selection:
                seconds=data['tests']['review_ms']/1000
                body+=f" {selection} intentos fuera de nombres directos suman {seconds:.2f} s de casos. Revisar dependencias con --list antes de afinar filtros. No implica ahorro."
            with db:
                cut=k.archive(db,'diagnostics/pw',dict(project=label,**data))
            card=dict(id=name,project=label,state='observación',tags=['playwright','rendimiento'],
                      version_id=1,evidence=['cut:'+cut],body=body)
            try:
                with path.open('x',encoding='utf8') as out:
                    out.write(k.markdown(card))
            except FileExistsError:
                return
        saved=k.parse(path)
        if saved['id']!=name or saved['project']!=label:
            raise ValueError('Ficha de otro proyecto')
        raw=k.encode(saved)
        with db:
            db.execute('INSERT OR IGNORE INTO revisions VALUES(?,?,?)',(name,saved['version_id'],raw))
            db.execute('INSERT OR IGNORE INTO cards VALUES(?,?)',(name,raw))
    finally:
        db.close()


def setup(db):
    db.execute("""CREATE TABLE IF NOT EXISTS diagnostics (
        project TEXT,period TEXT,stamp INTEGER,summary TEXT,PRIMARY KEY(project,period))""")


def latest(db,label):
    return {period:json.loads(summary) for period,summary in db.execute(
        'SELECT period,summary FROM diagnostics WHERE project=?',(label,))}


def run(db,now=None,force=False):
    setup(db)
    now=int(time.time()) if now is None else now
    results={}
    registered=list(db.execute('SELECT root,label FROM projects'))
    for root,label in registered:
        for period,seconds in WINDOWS.items():
            previous=db.execute('SELECT stamp FROM diagnostics WHERE project=? AND period=?',(label,period)).fetchone()
            if previous and not force and now-previous[0]<seconds:
                continue
            data=review(db,root,label,now-seconds,now)
            try:
                data['team']=teams.observe(label,now-seconds,now,period=='24h',{x[1] for x in registered})
            except (OSError,ValueError,TypeError,KeyError,sqlite3.Error):
                data['notes'].append('Datos de equipo no disponibles en este corte.')
            if period in ('7d','30d'):
                data['previous']=[dict(family=f,runs=n,failed=err) for f,n,err in db.execute(
                    """SELECT family,count(*),sum(code!=0) FROM runs WHERE project=? AND
                    phase='verificacion' AND at>=? AND at<? GROUP BY family""",
                    (label,now-2*seconds,now-seconds))]
            if not db.execute('SELECT 1 FROM projects WHERE label=?',(label,)).fetchone():
                break
            if period=='24h':
                try:
                    observation(label,data)
                except (OSError,ValueError,sqlite3.Error,KeyError):
                    data['notes'].append('No se pudo registrar la observación privada.')
            with db:
                db.execute('INSERT OR REPLACE INTO diagnostics VALUES(?,?,?,?)',
                           (label,period,now,json.dumps(data)))
        results[label]=latest(db,label)
    return results


def background(done):
    db=res.connect()
    try:
        while not done.is_set():
            if not (folder()/'pause-analysis').exists():
                try:
                    run(db)
                except (OSError,sqlite3.Error,ValueError):
                    print('Análisis aplazado por un error de lectura.',flush=True)
            done.wait(60)
    finally:
        db.close()
