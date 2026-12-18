"""Shared, user-local registry. Discovery never runs project scripts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

TECH = {'Spec Kit':('.specify','specs'), 'Tauri':('src-tauri','tauri.conf.json'),
        'Rust':('Cargo.toml',), 'SvelteKit':('svelte.config.js','svelte.config.ts','svelte.config.mjs'),
        'Wails':('wails.json',), 'Go':('go.mod',), 'Node':('package.json',)}
HARNESS = ('scripts/arnes','docs/arnes','scripts/verify.mjs','.local/arnes/guardia-cargo.ps1',
           '.local/arnes/guardia-e2e.ps1','.local/arnes/ejecuciones-v2.csv','.local/telemetria')
SKIP = {'node_modules','target','dist','build','vendor','__pycache__','venv'}


def identify(path):
    here=Path(path).expanduser().resolve(strict=True)
    if not here.is_dir() or not here.name or here==Path.home().resolve():
        raise ValueError('Indica una carpeta de proyecto')
    fallback=None
    home=Path.home().resolve()
    for p in (here,*here.parents):
        if not p.name or p==home:
            break
        if (p/'.git').is_dir():
            return p,False
        if (p/'.git').is_file():
            env={k:v for k,v in os.environ.items() if not k.startswith('GIT_')}
            common=Path(subprocess.check_output(
                ['git','--no-optional-locks','-C',str(p),'rev-parse','--path-format=absolute','--git-common-dir'],
                env=env,stderr=subprocess.DEVNULL,timeout=4).decode().strip()).resolve(strict=True)
            if common.name=='.git' and (common/'worktrees').is_dir():
                # Accept only a worktree with a corresponding Git administrative record.
                for link in (common/'worktrees').glob('*/gitdir'):
                    if Path(link.read_text('utf8').strip()).resolve()==p/'.git':
                        return common.parent,True
            return p,False
        if (p/'.specify').is_dir() or (p/'specs').is_dir():
            fallback=p
        if fallback is None and technologies(p):
            fallback=p
    return fallback or here,False


def technologies(root):
    return [k for k,files in TECH.items() if any((root/f).exists() for f in files)]


def schema(db):
    with db:
        db.execute('CREATE TABLE IF NOT EXISTS projects(root TEXT PRIMARY KEY,label TEXT UNIQUE)')
        db.execute('''CREATE TABLE IF NOT EXISTS catalog(
            id TEXT PRIMARY KEY,root TEXT UNIQUE,label TEXT UNIQUE COLLATE NOCASE,
            state TEXT NOT NULL,events INTEGER NOT NULL DEFAULT 1)''')
        for root,label in db.execute('SELECT root,label FROM projects'):
            db.execute("INSERT OR IGNORE INTO catalog VALUES(?,?,?,'active',1)",
                       (os.path.normcase(root),root,label))


def entry(db, path, action='inspect', events=None):
    root,worktree=identify(path)
    key=os.path.normcase(str(root))
    with db:
        if action!='inspect':
            db.execute('BEGIN IMMEDIATE')
        saved=db.execute('SELECT root,label,state,events FROM catalog WHERE id=?',(key,)).fetchone()
        if saved:
            stored,label,state,old=saved
        else:
            stored,label,state,old=str(root),root.name,'candidate',1
            if db.execute('SELECT 1 FROM catalog WHERE label=? COLLATE NOCASE',(label,)).fetchone():
                label+='-'+hashlib.sha256(key.encode()).hexdigest()[:10]
        if action in ('init','enable','exclude','remove','config'):
            if state=='excluded' and action not in ('enable','exclude'):
                raise ValueError('Proyecto excluido. Usa projects enable para reactivarlo.')
            if action=='config' and state!='active':
                raise ValueError('Primero registra el proyecto')
            state={'exclude':'excluded','remove':'inactive'}.get(action,'active')
            if events is not None:
                old=int(events)
            db.execute('''INSERT INTO catalog VALUES(?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET state=excluded.state,events=excluded.events''',
                (key,stored,label,state,old))
            if state=='active':
                db.execute('INSERT INTO projects VALUES(?,?) ON CONFLICT(root) DO NOTHING',(stored,label))
            else:
                db.execute('DELETE FROM projects WHERE root=?',(stored,))
        elif action!='inspect':
            raise ValueError('Acción desconocida')
    return dict(root=stored,label=label,state=state,worktree=worktree,events=bool(old) and state not in ('excluded','inactive'),
                tech=technologies(root),harness=[f for f in HARNESS if (root/f).exists()])


def discover(db,base,depth):
    base=Path(base).resolve(strict=True)
    if not base.is_dir() or not base.name or base==Path.home().resolve() or not 0<=depth<=4:
        raise ValueError('Indica un directorio autorizado y profundidad 0–4')
    seen=set()
    todo=[(base,0)]
    while todo:
        path,n=todo.pop()
        if db.execute("SELECT 1 FROM catalog WHERE id=? AND state='excluded'",
                      (os.path.normcase(str(path)),)).fetchone():
            continue
        if (path/'.git').exists() or technologies(path):
            result=entry(db,path)
            if result['state']!='excluded' and result['root'] not in seen and Path(result['root']).is_relative_to(base):
                yield result
                seen.add(result['root'])
            continue
        if n<depth:
            for child in sorted(path.iterdir(),reverse=True):
                if child.name.startswith('.') or child.name.lower() in SKIP or child.is_symlink():
                    continue
                if child.is_dir() and child.resolve()==child and child.resolve().is_relative_to(base):
                    todo.append((child,n+1))


def cli(db):
    parser=argparse.ArgumentParser(prog='agentforge projects')
    parser.add_argument('action',choices=['list','inspect','init','scan','exclude','enable','remove','config'])
    parser.add_argument('path',nargs='?')
    parser.add_argument('--depth',type=int,default=1)
    parser.add_argument('--events',choices=['on','off'])
    args=parser.parse_args()
    if args.action=='config' and not args.events:
        parser.error('Indica --events on u off')
    if args.events and args.action not in ('init','enable','config'):
        parser.error('--events solo es válido con init, enable o config')
    schema(db)
    if args.action=='list':
        result=[dict(r) for r in db.execute('SELECT label,root,state,events FROM catalog ORDER BY label')]
    elif args.action=='scan':
        if not args.path:
            parser.error('Indica el directorio autorizado')
        result=list(discover(db,args.path,args.depth))
    else:
        result=entry(db,args.path or '.',args.action,None if not args.events else args.events=='on')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from monitor import folder
    data=json.load(sys.stdin)
    action=sys.argv[1] if len(sys.argv)>1 else 'inspect'
    if action not in ('inspect','init'):
        raise ValueError('Operación no disponible desde el panel')
    db=sqlite3.connect(folder()/'resources.sqlite',timeout=3)
    schema(db)
    result=entry(db,data['root'],action)
    result.pop('root')
    print(json.dumps(result))
