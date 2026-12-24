"""Paired, closed trials and prospective rollout. No changes to external projects."""
from fractions import Fraction
import json
import sys

from audit import pilot


def compare(rows, *, risk, independent_review=False, critical=False, serious=0,
            security=False, infrastructure=False, contradictory=False):
    """One unit is one accepted task, including every attempt and review."""
    seen = set()
    groups = set()
    totals = [[0,0,0],[0,0,0]]
    differences = []
    quality = True
    for row in rows:
        identity = (row['project'],row['task'],row['base'])
        if not all(identity) or identity in seen:
            raise ValueError('Tarea duplicada o sin base')
        seen.add(identity)
        groups.add((row['project'],row['category'],row['unit'],row['baseline']['profile'],
                    row['candidate']['profile']))
        if len(groups)>1 or row['baseline']['profile']==row['candidate']['profile']:
            raise ValueError('Comparación heterogénea')
        if not row['controls'] or row['baseline']['checks']!=row['controls'] or row['candidate']['checks']!=row['controls']:
            raise ValueError('Controles no equivalentes')
        for index,name in enumerate(('baseline','candidate')):
            item=row[name]
            if item['accepted'] is not True:
                raise ValueError('Entrega sin cerrar')
            if item['quality'] is not True:
                quality = False
            for i,key in enumerate(('units','seconds','attempts')):
                value = item[key]
                if type(value) is not int or value<=0:
                    raise ValueError('Medición incompleta')
                totals[index][i] += value if key!='attempts' else int(value==1)
        differences.append(Fraction(row['candidate']['units'],row['baseline']['units']))
    n = len(seen)
    a,b = totals
    consumption = 100*(b[0]-a[0])/a[0] if n else None
    acceptance = 100*(a[2]-b[2])/n if n else None
    sustained = n>=3 and all(v>Fraction(6,5) for v in differences[-3:])
    decision = pilot.evaluate(risk=risk,pairs=n,quality_ok=quality,independent_review=independent_review,
                              consumption_pct=consumption,acceptance_drop_pp=acceptance,sustained=sustained,
                              critical=critical,serious=serious,security=security,infrastructure=infrastructure,
                              contradictory=contradictory)
    return dict(pairs=n,consumption_pct=consumption,acceptance_drop_pp=acceptance,
                seconds_pct=100*(b[1]-a[1])/a[1] if n else None,decision=decision)


def transition(stage, decision, approved=False):
    """Dry run for future assignments only. A reversal invalidates prior consent."""
    stages = ('pendiente','piloto','ampliación','completo')
    action = decision['action']
    if stage not in stages:
        raise ValueError('Fase desconocida')
    if action=='revertir':
        return dict(stage='pendiente',future='anterior',approvalRequired=True)
    if action in ('suspender','investigar'):
        return dict(stage=stage,future='anterior',approvalRequired=True)
    if action!='proponer' or approved is not True:
        return dict(stage=stage,future='sin ampliación',approvalRequired=True)
    return dict(stage=stages[min(stages.index(stage)+1,len(stages)-1)],
                future='solo alcance aprobado',approvalRequired=False)


if __name__=='__main__':
    try:
        data=json.load(sys.stdin)
        print(json.dumps(compare(**data),ensure_ascii=False))
    except (ValueError,TypeError,KeyError) as exc:
        sys.exit(str(exc))
