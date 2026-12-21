"""Cooperative Cargo admission for new builds. Never alters a running compiler."""
import http.client
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import tomllib

from plugin.monitor import folder

# CPU divisor, fraction of RAM to leave free, per-invocation ceiling.
PROFILES = {'interactive': (2,.18,4), 'balanced': (1.5,.15,6), 'conservative': (3,.22,2)}


def budget(mode, cores, total, available, rust, reserved, paused=False):
    """Memory arguments are bytes. Return None when limits are disabled."""
    if mode=='max':
        return None
    divisor, fraction, ceiling = PROFILES.get(mode, PROFILES['balanced'])
    limit = max(1,int(cores/divisor))
    reserve = max(min(total*.25,2*2**30),total*fraction)
    # Assume 2 GiB per new compiler on this machine, scaled down for small hosts.
    cost = min(2*2**30,total*.125)
    memory = max(0,int((available-reserve)/cost))
    # Do not assume existing rustc processes belong to a reservation. Counting
    # both can defer work, but avoids issuing duplicate slots during startup.
    free = max(0,min(limit-rust,memory)-reserved)
    return dict(limit=limit,rust=rust,reserved=reserved,free=0 if paused else free,
                jobs=0 if paused else min(free,ceiling),simulate=mode=='observe')


def active(db, ps):
    total = 0
    for pid,created,n in db.execute('SELECT pid,created,jobs FROM leases'):
        try:
            proc = ps.Process(pid)
            if proc.create_time()==created and proc.is_running():
                total += n
        except ps.NoSuchProcess:
            pass
        except ps.AccessDenied:
            total += n
    return total


def connect():
    db = sqlite3.connect(folder()/'cargo-leases.sqlite',timeout=2)
    db.execute('CREATE TABLE IF NOT EXISTS leases(pid INTEGER PRIMARY KEY, created REAL, jobs INTEGER)')
    return db


def reserve(db, ps, owner, state, label, ceiling):
    """Serialise concurrent starts, including the gap before the first rustc appears."""
    if state['mode'] in ('max','observe'):
        return None
    if label in state.get('holds',[]) or state.get('memory_guard'):
        return 0
    with db:
        db.execute('BEGIN IMMEDIATE')
        reserved = active(db,ps)
        memory = ps.virtual_memory()
        plan = budget(state['mode'],ps.cpu_count() or 1,memory.total,memory.available,
                      state['rust_count'],reserved)
        jobs = min(plan['jobs'],ceiling)
        if jobs:
            # One synchronous invocation per owner. The next transaction ignores
            # dead owners even after crashes, restarts or PID reuse.
            for pid,created in db.execute('SELECT pid,created FROM leases').fetchall():
                try:
                    if ps.Process(pid).create_time()==created:
                        continue
                except ps.NoSuchProcess:
                    pass
                except ps.AccessDenied:
                    continue
                db.execute('DELETE FROM leases WHERE pid=?',(pid,))
            db.execute('INSERT INTO leases VALUES(?,?,?)',(owner.pid,owner.create_time(),jobs))
        return jobs


def cargo_ceiling(cwd, env, cores):
    raw = env.get('CARGO_BUILD_JOBS')
    if raw is None:
        dirs = [p/'.cargo' for p in (cwd,*cwd.parents)]
        dirs.append(Path(env.get('CARGO_HOME',Path.home()/'.cargo')))
        for directory in dirs:
            path = directory/'config'
            if not path.is_file():
                path = directory/'config.toml'
            if path.is_file():
                with path.open('rb') as f:
                    raw = tomllib.load(f).get('build',{}).get('jobs')
                if raw is not None:
                    break
    if raw is None or raw=='default':
        return cores
    n = int(raw)
    if n==0:
        raise ValueError('CARGO_BUILD_JOBS no puede ser cero.')
    return max(1,cores+n) if n<0 else n


def read_state():
    from audit.observer import HOST, PORT
    conn=http.client.HTTPConnection(HOST,PORT,timeout=4)
    try:
        conn.request('GET','/governor')
        response=conn.getresponse()
        if response.status!=200:
            raise OSError('Sin lectura del observador')
        state=json.load(response)
    finally:
        conn.close()
    if not state.get('alive') or not 0<=time.time()-state.get('at',0)<=20 or 'rust_count' not in state:
        raise OSError('Sin muestra reciente de Cargo')
    return state


def main():
    import psutil as ps
    from audit.resources import connect as registry
    args=sys.argv[2:]
    guard=args==['--lexvox-guard']
    if not args or args==['--help']:
        print('agentforge rust --plan | agentforge rust cargo build | agentforge rust node script.mjs')
        return
    db=registry()
    try:
        roots={Path(r):label for r,label in db.execute('SELECT root,label FROM projects')}
    finally:
        db.close()
    cwd=Path.cwd().resolve()
    label=next((roots[p] for p in (cwd,*cwd.parents) if p in roots),None)
    if guard:
        label='LexVox'
    if not label or label not in roots.values():
        raise SystemExit('Ejecuta desde un proyecto registrado.')
    owner=ps.Process().parent() if guard else ps.Process()
    db=connect()
    try:
        ceiling=cargo_ceiling(cwd,os.environ,ps.cpu_count() or 1)
        if guard:
            ceiling=min(4,ceiling)
        waiting=False
        deadline=time.monotonic()+120
        while True:
            try:
                state=read_state()
            except (OSError,http.client.HTTPException):
                if not guard:
                    raise
                print('AgentForge sin lectura. Se usa un trabajo de Cargo.',file=sys.stderr)
                print(1)
                return
            if args==['--plan']:
                plan=state.get('cargo')
                hold=label in state.get('holds',[]) or bool(state.get('memory_guard'))
                jobs=None if state['mode'] in ('max','observe') else (0 if hold or not plan else min(ceiling,plan['jobs']))
                print(json.dumps(dict(project=label,mode=state['mode'],ceiling=ceiling,
                                      hold=hold,jobs=jobs,plan=plan)))
                return
            jobs=reserve(db,ps,owner,state,label,ceiling) if state['mode']==state['requested'] else 0
            if jobs!=0:
                break
            if time.monotonic()>=deadline:
                raise TimeoutError('Sin capacidad para otra compilación. Vuelve a intentarlo más tarde.')
            if not waiting:
                print('AgentForge · esperando capacidad para Cargo…',file=sys.stderr)
                waiting=True
            time.sleep(2)
        if guard:
            print(jobs or 'off')
            return
        env=os.environ.copy()
        if jobs:
            env['CARGO_BUILD_JOBS']=str(jobs)
            print(f'AgentForge · {label} · CARGO_BUILD_JOBS={jobs}',file=sys.stderr)
        raise SystemExit(subprocess.run(args,env=env).returncode)
    except (OSError,ValueError,sqlite3.Error,http.client.HTTPException,ps.Error) as exc:
        print(f'AgentForge · {exc}',file=sys.stderr)
        raise SystemExit(4)
    finally:
        db.close()
