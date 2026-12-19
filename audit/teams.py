"""Independent observations and paired accepted deliveries. No automatic policy changes."""
from collections import defaultdict, Counter
from contextlib import closing
from statistics import median
from datetime import datetime
import json

from audit import knowledge as k, context_usage, models
from audit.trace import intervals, TOKENS


def summarize(rows, label, start, end):
    levels, profiles = defaultdict(Counter), defaultdict(Counter)
    spans, sessions = [], set()
    for r in rows:
        if r.get('project') != label or r.get('kind') != 'turn':
            continue
        level = r.get('parallel')
        profile = tuple(str(r.get(key) or '—') for key in ('technology','role','model','effort'))
        sessions.add((r.get('profile'),r.get('session')))
        a,b = r.get('start'),r.get('finish')
        if type(a)==type(b)==int and a<b and b>start and a<end:
            spans.append((max(a,start),min(b,end)))
        for c in (levels[level if type(level)==int and level>=0 else -1],profiles[profile]):
            c['requests']+=1
            for key in ('input','output','cache','written'):
                value=r.get(key)
                if type(value)==int and value>=0:
                    c[key]+=value
                else:
                    c[key+'_missing']+=1
    def totals(c):
        return [c['requests']]+[None if c[key+'_missing'] else c[key]
                                for key in ('input','output','cache','written')]
    return dict(sessions=len(sessions),timing=intervals(spans),
                levels=[[n,*totals(c)] for n,c in sorted(levels.items())],
                profiles=[[*p,*totals(c)] for p,c in sorted(profiles.items())])


def pairs(attempts):
    groups=defaultdict(lambda:defaultdict(dict))
    for a in attempts:
        if not a['complete'] or a['decision']!='aceptado' or not a['wall_ms']:
            continue
        models=tuple(sorted(set((e.get('provider'),e.get('model'),e.get('effort'))
                                for e in a['executions']),key=str))
        if not models or any(not all(m) for m in models):
            continue
        key=(a['project'],a['spec'],a['task'],a['base'],models,
             tuple(sorted(set(c['name'] for c in a['checks']))))
        refs=tuple(sorted(e['ref'] for e in a['executions']))
        groups[key][a['agent_intervals']['peak']][refs]=a
    diffs=defaultdict(list)
    for levels in groups.values():
        for peak, alternatives in levels.items():
            if peak<2 or 1 not in levels:
                continue
            for (ids,x),(other,y) in zip(sorted(levels[1].items()),sorted(alternatives.items())):
                if set(ids).intersection(other):
                    continue
                diffs[peak].append([x['wall_ms']-y['wall_ms'],y['failures']-x['failures'],
                                    *[y['tokens'][t]-x['tokens'][t] for t in TOKENS]])
    return [[peak,len(samples),*[median(column) for column in zip(*samples)]]
            for peak,samples in sorted(diffs.items())]


def observe(label,start,end,daily=False,projects=()):
    path=k.folder()/'monitor.sqlite'
    data={}
    if path.exists():
        with closing(k.readonly(path)) as db:
            rows=db.execute('SELECT data FROM events WHERE at>=? AND at<?',(start,end))
            data=summarize((json.loads(r[0]) for r in rows),label,start*1000,end*1000)
            data['context']=context_usage.load(db,label,start,end)
    with closing(k.database()) as db:
        past=db.execute("SELECT data FROM cuts WHERE source='trace/v1' AND at>=? AND at<? ORDER BY at",
                        (start*10**9,end*10**9))
        # Include only closures in this window. Older archives lack closure timestamps.
        attempts=[a for raw, in past for a in json.loads(raw)['attempts']
                  if (a['project']==label or a['project'] in projects) and start*1000<=(a.get('closed_ms') or -1)<end*1000]
        attempts=list({(a['project'],a['spec'],a['task'],a['base'],a['number'],
                        tuple(sorted(e['ref'] for e in a['executions']))):a for a in attempts}.values())
        data['models']=models.assess(attempts,label)
        attempts=[a for a in attempts if a['project']==label]
        data['accepted']=sum(a['complete'] and a['decision']=='aceptado' for a in attempts)
        data['pairs']=pairs(attempts)
        data['incomplete']=len(attempts)-data['accepted']
        data['recommendation']='Sin pares comparables. Mantén la configuración y registra entregas equivalentes hasta su aceptación.'
        if data['pairs']:
            candidates=[p for p in data['pairs'] if p[1]>=3 and p[2]>0 and all(v<=0 for v in p[3:])]
            data['recommendation']='Confianza exploratoria. Revisa los costes y fallos antes de ensayar otra configuración.'
            if candidates:
                peak=max(candidates,key=lambda p:p[2])[0]
                data['recommendation']=f'Confianza exploratoria. Ensaya un pico de {peak} agentes frente a uno con el mismo presupuesto y controles. No cambiar automáticamente.'
        if daily and (data.get('levels') or attempts or data.get('context')):
            with db:
                cut=k.archive(db,'teams/v1',dict(project=label,start=start,end=end,summary=data))
            key=k.signature(label)[:12]
            day=datetime.fromtimestamp(end).strftime('%Y%m%d')
            name=f'AF-{key.upper()}-TEAM-{day}'
            path=k.folder()/'private'/key/(name+'.md')
            if not path.exists():
                path.parent.mkdir(parents=True,exist_ok=True)
                count=sum(r[1] for r in data.get('levels',[]))
                body=(f"24 h hasta {datetime.fromtimestamp(end):%d/%m/%Y %H:%M}. "
                      f"{count} peticiones en el monitor. {data['accepted']} intentos aceptados con traza completa. "
                      f"{sum(p[1] for p in data['pairs'])} pares de referencia. "+data['recommendation'])
                choices=data['models']['rows']
                body+=f" Modelos y esfuerzo · {len(choices)} comparaciones entre perfiles."
                if choices:
                    first=choices[0]
                    body+=f" {first['group']} · {first['role']} · A {first['a']} · B {first['b']}. {first['goals']['calidad']} según fallos y retrabajo en {first['n']} pares. Confianza {first['confidence']}."
                if data.get('context'):
                    ctx=data['context']
                    body+=f" Contexto documental observado · {ctx['shared']} compartidos y {ctx['exclusive']} de un solo lector. Las relecturas no prueban desperdicio."
                card=dict(id=name,project=label,state='observación',tags=['agentes','paralelismo','tokens','modelos'],
                          version_id=1,evidence=['cut:'+cut],body=body)
                try:
                    with path.open('x',encoding='utf8') as out:
                        out.write(k.markdown(card))
                except FileExistsError:
                    pass
    return data
