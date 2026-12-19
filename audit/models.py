"""Only compare matched, explicitly classified attempts; never dispatch agents."""
from collections import Counter, defaultdict
from itertools import combinations
from statistics import median
import re
from audit.trace import TOKENS

KINDS=('documentacion','interfaz','implementacion','revision','pruebas','diagnostico','arquitectura','automatizacion')
LEVELS=('baja','media','alta')
RISKS=('bajo','medio','alto')


def suggest(title):
    """Provisional labels for review. Never persist or use these as measured facts."""
    text=title.casefold()
    high=bool(re.search(r'credencial|autentic|permis|secreto|cifrad|migraci|borrad|pagos|seguridad|auth|delete|payment',text))
    kinds=(('arquitectura',r'arquitect|refactor|architecture'),
           ('diagnostico',r'diagn[oó]st|investig|depura'),
           ('revision',r'revisar|review|auditar'),
           ('documentacion',r'documenta|readme|manual|gu[ií]a'),
           ('pruebas',r'playwright|tests?|pruebas?|validar'),
           ('automatizacion',r'script|automatiza|contador'),
           ('interfaz',r'interfaz|css|bot[oó]n|panel|estilos'))
    work=next((k for k,p in kinds if re.search(p,text)),'implementacion')
    hard=high or work=='arquitectura' or bool(re.search(r'concurren|integraci|multiplataforma',text))
    simple=work=='documentacion' or bool(re.search(r'errata|ortograf',text))
    return dict(work=work,difficulty='alta' if hard else 'baja' if simple else 'media',
                risk='alto' if high else 'bajo' if simple and not hard else 'medio')


def classify(a):
    task=a.get('work')
    if not task:
        return None
    return (a.get('technology'),task,a.get('difficulty'),a.get('risk'))


def assess(attempts,label):
    groups=defaultdict(list)
    blocked={(a['project'],a['spec'],a['task'],a['base']) for a in attempts
             if not a['complete'] or a['decision']!='aceptado'}
    classes=set()
    counts=Counter()
    for a in attempts:
        category=classify(a)
        local=a['project']==label
        if not category or not all(category):
            if local:
                counts['unclassified']+=1
            continue
        if local:
            classes.add(category)
            counts['classified']+=1
            if a['decision'] in ('devuelto','rechazado'):
                counts['returned']+=1
        crew=tuple(sorted((e['role'],e.get('provider') or '',e.get('model') or '',e.get('effort') or '')
                          for e in a['executions']))
        key=(category,a['project'],a['spec'],a['task'],a['base'])
        groups[key].append((a,crew))
    samples=defaultdict(list)
    for (category,project,spec,task,base),items in groups.items():
        if category not in classes or (project,spec,task,base) in blocked:
            continue
        # Reject the entire task when quality or accounting is incomplete.
        if any(not a['complete'] or a['decision']!='aceptado' or not a['wall_ms']
               or a.get('rework') is None or not crew or not all(all(e) for e in crew)
               for a,crew in items):
            continue
        used=set()
        for (x,c),(y,d) in combinations(sorted(items,key=lambda item:item[1]),2):
            if (len(c)!=len(d) or x['agent_intervals']['peak']!=y['agent_intervals']['peak']
                    or set(x['required'])!=set(y['required'])
                    or {e['name'] for e in x['checks']}!={e['name'] for e in y['checks']}):
                continue
            left=list((Counter(c)-Counter(d)).elements())
            right=list((Counter(d)-Counter(c)).elements())
            if len(left)!=1 or len(right)!=1 or left[0][0]!=right[0][0]:
                continue
            left,right=left[0],right[0]
            if {e['ref'] for e in x['executions']} & {e['ref'] for e in y['executions']}:
                continue
            # One vote per task and configuration pair.
            key=(category,left,right,c,x['agent_intervals']['peak'],tuple(sorted(x['required'])))
            if key in used:
                continue
            used.add(key)
            samples[key].append((project,[y['wall_ms']-x['wall_ms'],y['failures']-x['failures'],
                                           y['rework']-x['rework'],*[y['tokens'][k]-x['tokens'][k] for k in TOKENS]]))
    rows=[]
    for (category,left,right,crew,peak,checks),records in samples.items():
        local=sum(p==label for p,_ in records)
        if not local:
            continue
        delta=[median(values) for values in zip(*(v for _,v in records))]
        n=len(records)
        projects=len(set(p for p,_ in records))
        recommendations={}
        for goal in ('velocidad','ahorro','calidad'):
            answer='Mantener · muestra insuficiente'
            if n>=3 and local>=2:
                answer='Mantener · resultados mixtos'
                for sign,option in ((1,'B'),(-1,'A')):
                    def favorable(values):
                        ms,errors,rework,*tokens=[sign*t for t in values]
                        if errors>0 or rework>0:
                            return False
                        if goal=='velocidad':
                            return ms<0
                        if goal=='ahorro':
                            return max(tokens)<=0 and min(tokens)<0
                        return errors<0 or rework<0
                    if favorable(delta) and sum(favorable(values) for _,values in records)*3>=2*n:
                        answer='Ensayar '+option
                        break
            if category[3]=='alto':
                answer='Mantener · riesgo alto, revisar evidencia'
            recommendations[goal]=answer
        rows.append(dict(group=' · '.join(category),role=left[0],a=' / '.join(left[1:]),
                         b=' / '.join(right[1:]),local=local,n=n,projects=projects,peak=peak,
                         confidence='exploratoria' if n>=3 and local>=2 else 'insuficiente',
                         delta=delta,goals=recommendations))
    return dict(counts=dict(counts),rows=rows)


def scripts(rows):
    counts=Counter((r['family'],r['fingerprint']) for r in rows if r['fingerprint'] and not r['code'])
    grouped=defaultdict(list)
    for (family,_),n in counts.items():
        if n>=3 and family not in ('other','otra'):
            grouped[family].append(n)
    return sorted([[family,len(values),sum(values)] for family,values in grouped.items()],
                  key=lambda r:-r[2])[:5]

if __name__=='__main__':
    import sys
    for line in sys.stdin:
        if line.strip():
            result=suggest(line)
            print('Propuesta para revisar · '+' '.join('--'+k+' '+v for k,v in result.items()))
