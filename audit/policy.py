"""Local proposals only. No dispatch or provider clients."""
import argparse
from contextlib import closing
from datetime import date
import json
from pathlib import Path
import sqlite3
import time

from audit import knowledge, models

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'policies/selection.v1.json'
DOC = ROOT / 'docs/politicas/MATRIZ.md'


def load():
    p = json.loads(SOURCE.read_text(encoding='utf-8-sig'))
    for table, key in [('projects','name'), ('catalog','id'), ('assignments','id'), ('decisions','id')]:
        if len({r[key] for r in p[table]}) != len(p[table]):
            raise ValueError('Identificador duplicado en '+table)
    catalog = {r['id']:r for r in p['catalog']}
    for options in [a['options'] for a in p['assignments']] + list(p['profiles'].values()):
        for opt in options:
            if opt['effort'] not in catalog.get(opt['model'], {}).get('efforts', []):
                raise ValueError('Combinación desconocida')
    if p['budget']['enabled'] or p['budget']['api_limit'] != 0:
        raise ValueError('La versión de simulación no permite gasto')
    return p


def comparisons(p, path):
    names = [r['name'] for r in p['projects'] if r['name'] != 'Laboratorio']
    end = int(time.time())
    start = end - 30*86400
    attempts = {}
    try:
        with closing(knowledge.readonly(path)) as db:
            for raw, in db.execute("SELECT data FROM cuts WHERE source='trace/v1' AND at>=? AND at<? ORDER BY at",
                                   (start*10**9, end*10**9)):
                for a in json.loads(raw)['attempts']:
                    if a['project'] in names and start*1000 <= (a.get('closed_ms') or -1) < end*1000:
                        key = (a['project'],a['spec'],a['task'],a['base'],a['number'],
                               tuple(sorted(e['ref'] for e in a['executions'])))
                        attempts[key] = a
        rows = []
        for name in names:
            result = models.assess([a for a in attempts.values() if a['project']==name], name)
            rows.append(dict(project=name, classified=result['counts'].get('classified',0),
                             pairs=sum(r['local'] for r in result['rows'])))
        return rows
    except (sqlite3.Error, KeyError, TypeError, ValueError, OSError):
        return [dict(project=n, classified='Sin datos', pairs='Sin datos') for n in names]


def dashboard():
    p = load()
    p['comparisons'] = comparisons(p, knowledge.folder()/'knowledge.sqlite')
    return p


def find(rows, key, value):
    for row in rows:
        if row[key] == value:
            return row
    raise ValueError('Selección desconocida para '+key)


def simulate(data, p=None):
    p = p or load()
    dims = p['dimensions']
    if not isinstance(data, dict) or set(data)-set(dims)-{'project','task','provider'}:
        raise ValueError('Formulario inválido')
    project = find(p['projects'],'name',data.get('project'))
    task = find(p['assignments'],'id',data.get('task'))
    d = {k:data.get(k, v['values'][0]) for k,v in dims.items()}
    for k,v in d.items():
        if v not in dims[k]['values']:
            raise ValueError('Valor inválido para '+dims[k]['label'])
    requested = data.get('provider','')
    if requested != '' and requested not in p['sources']:
        raise ValueError('Proveedor desconocido')
    providers = [b for b in project['providers'] if not requested or requested==b]
    if project['proposalOnly'] and task['id'] != 'diagnostico':
        providers = [b for b in providers if b!='OpenAI']
    risks = p['risks']
    risk = max(risks.index(d['risk']), 4 if d['reversal']=='irreversible' else
               3 if d['reversal']=='difícil' or task['id']=='revision' else
               2 if d['dependencies']=='externas' or d['verification']=='incierta' else 0)
    reasons = [project['note'], task['basis']]
    if risks[risk]!=d['risk']:
        reasons.append('Riesgo elevado por función, reversión, dependencias o verificación.')
    hard = (risk>=3 or d['difficulty']=='alta' or d['ambiguity']=='alta' or
            d['scope']=='transversal' or d['verification']=='incierta' or d['failures']=='1')
    small = (risk<=1 and d['difficulty']=='baja' and d['verification']=='automática'
             and d['context']=='acotado' and d['scope']=='puntual')
    options = task['options']
    if hard and task['id']!='revision':
        options = p['profiles']['complex']
        reasons.append('Perfil complejo por riesgo, dificultad, alcance, incertidumbre o reintento.')
    elif task['id'] in ('documentacion','pruebas') and not small:
        options = find(p['assignments'],'id','implementacion')['options']
        reasons.append('Reservar perfiles ligeros para contratos pequeños verificables.')
    if d['failures']=='1':
        reasons.append('Aislar infraestructura y contexto antes de reintentar.')

    def allowed(group):
        return [o for o in group if find(p['catalog'],'id',o['model'])['provider'] in providers]

    choices = allowed(options)
    reviewers = allowed(p['profiles']['review'])
    review = task['id']!='revision' and (risk>=3 or task['id']=='arquitectura')
    stops = []
    if not p['simulate'] or date.today()>date.fromisoformat(p['expires']):
        stops.append('Simulación desactivada o política caducada.')
    if not choices or (review and not reviewers):
        stops.append('Sin combinación compatible con el proyecto y las funciones necesarias.')
    if d['capacity']!='suficiente':
        stops.append('Esperar a confirmar capacidad y presupuesto. Mantener el nivel de calidad.')
    if d['failures']=='2+':
        stops.append('Detener y replantear la hipótesis antes de otro intento.')
    team = []
    if not stops:
        team.append(dict(role=task['role'], **choices[0]))
        if review:
            team.append(dict(role='Revisión independiente en otra sesión', **reviewers[0]))
        reasons.append('Primera opción compatible según el orden propuesto para la tarea.')
    if risk>=3:
        reasons.append('Exigir autorización humana y revisión independiente antes de aplicar.')
    check = {'Rust':'cargo test','Go':'go test','web':'teclado y capturas',
             'Python':'unittest','SQL':'ensayo en copia y reversión'}.get(d['tech'],'pruebas de contrato')
    return dict(team=team, reasons=reasons+stops, blocked=bool(stops), goal=task['goal'],
                escalate=task['escalate'], confidence='Hipótesis sin validar',
                alternatives=[] if stops else choices[1:], risk=risks[risk],
                context=('Dividir por módulo y entregar referencias' if d['context']=='extenso'
                         else 'Compartir solo contrato, archivos afectados y pruebas')+' sin secretos.',
                verification=d['verification']+' · '+check)


def render(p):
    def profiles(options):
        return ', '.join(o['model']+' '+o['effort'] for o in options)
    lines = ['# Matriz de selección '+p['version'], '', p['status']+'. Revisar antes del '+p['expires']+'.',
             '', 'Generada desde [la política](../../policies/selection.v1.json).',
             'Consultar [auditoría](AUDITORIA.md), [fuentes](INVESTIGACION.md) y [protocolo](README.md).',
             '', '## Preferencias candidatas por orden de evaluación', '',
             '| Tarea | Función | Perfiles | Objetivo | Escalado |','|---|---|---|---|---|']
    for a in p['assignments']:
        lines.append(' | '.join(['',a['task'],a['role'],profiles(a['options']),a['goal'],a['escalate'],'']).strip())
    lines += ['', 'En tareas complejas se evalúan '+profiles(p['profiles']['complex'])+'.',
              'Para revisión independiente se evalúan '+profiles(p['profiles']['review'])+'.',
              '', '## Excepciones por proyecto', '']
    lines += [f"- **{r['name']}** ({', '.join(r['providers'])}). {r['note']}" for r in p['projects']]
    lines += ['', '## Decisiones', '']+[f"- **{r['id']} · {r['title']}**. {r['rule']}" for r in p['decisions']]
    lines += ['', '## Ensayos pendientes', '',p['budget']['rule'],'',' → '.join(p['maturity']), '',
              'Mínimos propuestos para abrir revisión de pares equivalentes por riesgo, sin promoción automática.',
              ', '.join(f'{r} {n}' for r,n in zip(p['risks'],p['minimumPairs']))+'.','']
    lines += [f"- **{r['id']} · {r['task']}**. {r['criterion']}" for r in p['experiments']]
    guard = p['guard']
    lines += ['', '## Criterios de vigilancia', '',
              'Ahorro mínimo para recomendar por coste, sujeto a calidad y aprobación humana.',
              ', '.join(f'{risk} {n} %' if n else f'{risk} sin mínimo económico'
                        for risk,n in zip(p['risks'],guard['minSavings']))+'.', '',
              f"Con evidencia comparable suficiente, revertir si la aceptación inicial cae más de {guard['acceptancePoints']} puntos. Suspender si el consumo aumenta de forma sostenida más del {guard['consumption']} %."]
    return '\n'.join(lines)+'\n'


def main():
    p = load()
    parser = argparse.ArgumentParser(description='Simulación local sin ejecución')
    parser.add_argument('--preview',action='store_true')
    parser.add_argument('--render',action='store_true')
    parser.add_argument('--project',default='Laboratorio')
    parser.add_argument('--task',choices=[a['id'] for a in p['assignments']])
    parser.add_argument('--provider',default='')
    parser.add_argument('--title')
    for k,v in p['dimensions'].items():
        parser.add_argument('--'+k,choices=v['values'])
    args = vars(parser.parse_args())
    if args.pop('preview'):
        from audit.observer import preview
        return preview()
    if args.pop('render'):
        DOC.write_text(render(p),encoding='utf8')
        return
    title = args.pop('title')
    data = {k:v for k,v in args.items() if v is not None}
    if title:
        guess = models.suggest(title)
        data.setdefault('task',guess.pop('work'))
        data.setdefault('difficulty',guess['difficulty'])
        if p['risks'].index(guess['risk']) > p['risks'].index(data.get('risk','trivial')):
            data['risk'] = guess['risk']
    try:
        result = simulate(data,p)
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(dict(input=data,result=result),ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
