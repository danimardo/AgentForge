"""Offline comparisons and resource scheduling simulations. Never starts jobs."""
import hashlib
import json
from pathlib import Path
import argparse
import statistics
import math


def numeric(value):
    if type(value) not in (int,float) or not math.isfinite(value) or value<0:
        raise ValueError('Se requiere una medida no negativa')
    return value


def compare(data):
    pairs={}
    for item in data['runs']:
        key=tuple(item[k] for k in ('work','revision','machine','cache','checks','provider','model'))
        if not all(key) or item['variant'] not in ['A','B']:
            raise ValueError('Faltan controles comparables')
        pair=pairs.setdefault((key,item['block']),{})
        if item['variant'] in pair:
            raise ValueError('Variante repetida dentro del bloque')
        pair[item['variant']]=item
    deltas=[]
    for pair in pairs.values():
        if set(pair)!={'A','B'}:
            raise ValueError('Bloque incompleto')
        a,b=pair['A'],pair['B']
        if any(x['accepted'] is not True or numeric(x['defects'])>0 for x in (a,b)):
            return {'state':'calidad pendiente','pairs':len(pairs)}
        deltas.append({k:numeric(a[k])-numeric(b[k]) for k in ('seconds','input','output','read','write')})
    if not deltas:
        raise ValueError('Sin pares')
    return {'state':'descriptivo','pairs':len(deltas),
            'median_A_minus_B':{k:statistics.median(d[k] for d in deltas) for k in deltas[0]},
            'net_elapsed_seconds':sum(d['seconds'] for d in deltas)-numeric(data['study_seconds']),
            'net_input_output':sum(d['input']+d['output'] for d in deltas)-numeric(data['study_input_output']),
            'policy_approved':False}


def schedule(data):
    jobs={j['id']:j for j in data['jobs']}
    if len(jobs)!=len(data['jobs']):
        raise ValueError('Identificador duplicado')
    ordered=sorted(jobs.values(),key=lambda j:-(numeric(j['priority'])+numeric(j['wait'])//300))
    active=[j for j in ordered if j['state']=='running']
    stopped=data.get('emergency') is not False
    cpu,ram=data.get('cpu'),data.get('ram')
    fresh=numeric(data['age'])<=30 and all(type(n) in (float,int) and 0<=n<=100 for n in (cpu,ram))
    heavy={'rust','e2e','full'}
    out=[]
    for job in ordered:
        if job['state']!='queued':
            continue
        need=[dep for dep in job['requires'] if jobs.get(dep,{}).get('state')!='passed']
        reason='compatible'
        if stopped:
            reason='pausa'
        elif need:
            reason='dependencia sin verificar'
        elif job['kind'] not in heavy|{'light','review'}:
            reason='tipo desconocido'
        elif job['kind'] in heavy:
            if not fresh:
                reason='faltan datos actuales'
            elif cpu>=90 or ram>=90:
                reason='presión de recursos'
            elif any(x['kind'] in heavy for x in active):
                reason='control pesado reservado'
        if reason=='compatible':
            active.append(job)
        out.append(dict(id=job['id'],reason=reason,waiting_for=need))
    return {'mode':'simulación','jobs':out,'debt':[k for k,j in jobs.items()
            if j.get('mandatory',True) and j['state']!='passed'],'launched':0}


def impacted(data, root):
    root=root.resolve(strict=True)
    by_id={s['id']:s for s in data['units']}
    if len(by_id)!=len(data['units']):
        raise ValueError('Unidad duplicada')
    hashes={}
    pending=set()
    files={}
    def fingerprint(key):
        if key in pending:
            raise ValueError('Dependencia circular')
        if key in hashes:
            return hashes[key]
        pending.add(key)
        unit=by_id[key]
        sources={}
        for filename in unit['sources']:
            path=(root/filename).resolve(strict=True)
            rel=path.relative_to(root)
            if not path.is_file() or any(p in ('.git','.local') or p.startswith('.env') for p in rel.parts):
                raise ValueError('Fuente no admisible')
            if path not in files:
                with path.open('rb') as stream:
                    files[path]=hashlib.file_digest(stream,'sha256').hexdigest()
            sources[filename]=files[path]
        deps=[fingerprint(k) for k in unit.get('requires',[])]
        text=json.dumps([unit,sources,deps],sort_keys=True)
        hashes[key]=hashlib.sha256(text.encode()).hexdigest()
        pending.remove(key)
        return hashes[key]
    for key in by_id:
        fingerprint(key)
    old=data.get('previous',{})
    changed=[k for k in hashes if old.get(k)!=hashes[k]]
    removed=[k for k in old if k not in hashes]
    return dict(hashes=hashes,changed=changed,removed=removed,
                reused=[k for k in hashes if old.get(k)==hashes[k]],
                rebuild_timeline=bool(changed or removed or list(old)!=list(by_id)))


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['compare','schedule','impact'])
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--root',type=Path)
    args=parser.parse_args()
    data=json.loads(args.manifest.read_text('utf-8-sig'))
    if args.action=='impact':
        result=impacted(data,args.root or args.manifest.parent)
    else:
        result={'compare':compare,'schedule':schedule}[args.action](data)
    print(json.dumps(result,indent=2,ensure_ascii=False))


if __name__=='__main__':
    main()
