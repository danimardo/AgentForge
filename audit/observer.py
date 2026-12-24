"""Per-user sampler. Loopback only, no project mutations."""
import argparse
import sqlite3
import subprocess
from contextlib import closing
import http.client
import datetime as dt
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import threading
import time

from audit.resources import connect, register, report, ingest, source_path
from plugin.monitor import folder
from audit import watch, policy, diagnostics, windows_features, cargo_budget
from audit.dashboard import Dashboard, effective
from plugin import projects
from audit.governor import Governor, LIMITS
from audit.live_processes import LiveProcesses, WATCH
from audit.workloads import BATCH, inspect_command

HOST, PORT = '127.0.0.1', 18743
STOP = folder()/'pause-observer'
PAGE = Path(__file__).with_name('resources.html')
LIMIT = 128*1024*1024


def busy(exc):
    return (getattr(exc,'sqlite_errorcode',0) & 255) in (sqlite3.SQLITE_BUSY,sqlite3.SQLITE_LOCKED)


def refresh(db, changed=None):
    results = {}
    for root,label in list(db.execute('SELECT * FROM projects')):
        try:
            if changed is not None:
                stamp = source_path(root,label).stat().st_mtime_ns
                if stamp == changed.get(label):
                    continue
            results[label] = ingest(db,root,label)
            if changed is not None:
                changed[label]=stamp
        except sqlite3.OperationalError as exc:
            if not busy(exc):
                raise
            db.rollback()
            results[label]=dict(status='base ocupada, lectura aplazada')
        except OSError:
            results[label] = dict(status='registro no disponible')
    return results


def period(db, hours):
    end = int(time.time())+1
    return report(db,end-hours*3600,end)


def sample_loop(done, web):
    try:
        sample(done, web)
    finally:
        web.governor.restore()


def sample(done, web):
    import psutil as ps
    db = connect()
    leases = cargo_budget.connect()
    proc = ps.Process()
    live = LiveProcesses(ps,web.governor.user)
    ps.cpu_percent()
    proc.cpu_percent()
    previous = time.monotonic()
    disk = None
    delay = 1
    while not done.wait(delay):
        now = time.monotonic()
        elapsed = now-previous
        previous = now
        cpu = ps.cpu_percent()
        memory = ps.virtual_memory()
        ram = memory.percent
        candidates, watched, kinds = [], [], {}
        roots = [Path(r) for r, in db.execute('SELECT root FROM projects')]
        for p in ps.process_iter(['name']):
            name = (p.info['name'] or '').lower().removesuffix('.exe')
            if (name in ('cargo','rustc') or name in WATCH) and p.pid!=proc.pid:
                try:
                    current = ps.Process(p.pid)
                    if current.name().lower().removesuffix('.exe') == name:
                        kind = None
                        if name in WATCH:
                            try:
                                kind = inspect_command(current,name,roots,web.governor.user)
                            except (ps.Error,OSError,RuntimeError,ValueError):
                                pass
                            if kind:
                                kinds[current] = kind
                        target = watched if name in WATCH and kind not in BATCH else candidates
                        target.append((current,name))
                except ps.Error:
                    pass
        cargo = sum(name=='cargo' for _,name in candidates)
        rust = sum(name=='rustc' for _,name in candidates)
        try:
            counters = ps.disk_io_counters()
            size = counters.read_bytes+counters.write_bytes if counters else None
        except (OSError,RuntimeError):
            size = None
        rate = round((size-disk)/elapsed/2**20,2) if size is not None and disk is not None and size>=disk else None
        disk = size
        config = web.dashboard.config
        wall = time.time()
        priorities = {label:effective(config,label,wall)['priority']
                      for label, in db.execute('SELECT label FROM projects')}
        web.governor.tick(db,cpu,ram,rate,candidates,web.mode,now,priorities,memory.available)
        try:
            reserved = cargo_budget.active(leases,ps)
            web.cargo = cargo_budget.budget(web.mode,live.cores,memory.total,memory.available,
                                             rust,reserved,bool(web.governor.status.get('memory_guard')))
        except sqlite3.Error:
            web.cargo = None
        web.building = bool(cargo or reserved) if web.cargo is not None else True
        web.rust_count = rust
        web.processes = live.read(db,candidates+watched,web.governor,kinds)
        web.load = cpu,ram,rate
        errors = {label:count for label,(_,count) in web.dashboard.health.items()}
        web.alerts.check(cpu,ram,errors,True,web.governor.status.get('memory_guard'))
        delay = 2 if candidates or web.mode!='observe' or cpu>=75 or (rate or 0)>=300 else 5
        if ram>=80:
            delay = 1
        try:
            with db:
                db.execute('INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,?,?,?,?)',
                           (time.time(),cpu,ram,rate,cargo,rust,
                            round(proc.cpu_percent()/(ps.cpu_count() or 1),2),
                            round(proc.memory_info().rss/2**20,1),round(elapsed,3)))
        except sqlite3.OperationalError as exc:
            if not busy(exc):
                raise
    leases.close()
    db.close()


class Local(BaseHTTPRequestHandler):
    def handle(self):
        # Navigating away during a report can close the socket. Avoid the
        # default traceback handler when running under windowless pythonw.
        try:
            super().handle()
        except (ConnectionError, TimeoutError):
            return

    def setup(self):
        self.request.settimeout(2)
        super().setup()

    def log_message(self,*args):
        pass

    def state(self):
        return dict(self.server.governor.status, requested=self.server.mode,
                    cargo=self.server.cargo,rust_count=self.server.rust_count,
                    alive=self.server.worker.is_alive())

    def do_POST(self):
        host = '%s:%s'%self.server.server_address
        mode = self.path.removeprefix('/mode/')
        if (self.headers.get('Host') != host or self.headers.get('Origin') != 'http://'+host
                or self.headers.get('X-AgentForge') != {'/settings':'settings','/models/simulate':'simulate','/models/pause':'pause'}.get(self.path,'mode')):
            return self.send_error(403)
        try:
            if self.path in ('/settings','/models/simulate','/models/pause'):
                size = int(self.headers.get('Content-Length',0))
                if not 0<size<=32768 or self.headers.get_content_type()!='application/json':
                    return self.send_error(400)
                data = json.loads(self.rfile.read(size))
                if self.path=='/models/pause':
                    if not isinstance(data,dict) or set(data)!={'paused'}:
                        return self.send_error(400)
                    watch.pause(folder(),data['paused'])
                    self.send_response(204)
                    self.end_headers()
                    return
                if self.path=='/models/simulate':
                    body = json.dumps(policy.simulate(data)).encode()
                    self.send_response(200)
                    self.send_header('Content-Type','application/json')
                    self.send_header('Cache-Control','no-store')
                    self.send_header('Content-Length',str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                    return
                self.server.dashboard.change(self.server.registry,data)
            elif self.path.startswith('/mode/') and mode in LIMITS:
                if not self.server.worker.is_alive():
                    return self.send_error(503)
                self.server.dashboard.save(mode=mode)
                self.server.mode = mode
            else:
                return self.send_error(403)
        except (ValueError,OSError,sqlite3.Error,RuntimeError) as exc:
            body = str(exc).encode('utf8')
            self.send_response(400)
            self.send_header('Content-Type','text/plain; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if self.headers.get('Host')!='%s:%s'%self.server.server_address:
            return self.send_error(403)
        if self.path=='/':
            body,kind = PAGE.read_bytes().replace(b'<!--model-center-->', b'<a href="/models" style="color:inherit">Centro de modelos</a> '),'text/html'
        elif self.path == '/models':
            body,kind = PAGE.with_name('model_center.html').read_bytes(),'text/html'
        elif self.path == '/models/data':
            payload = policy.dashboard()
            payload['watch'] = watch.snapshot(folder())
            payload['watch']['scheduler'] = hasattr(self.server,'worker') or getattr(self.server,'companion',False)
            body,kind = json.dumps(payload).encode(),'application/json'
        elif self.path == '/governor':
            body,kind=json.dumps(self.state()).encode(),'application/json'
        elif self.path in ('/data/2','/data/24','/data/168'):
            db = connect()
            try:
                data = period(db,int(self.path.split('/')[-1]))
                dashboard = self.server.dashboard
                data['settings'] = dashboard.settings(db)
                for label,info in data['projects'].items():
                    info['overview'] = dashboard.overview(label,info,time.time())
                    info['diagnostics']=diagnostics.latest(db,label)
                data['analysis']=not (folder()/'pause-analysis').exists() and self.server.analyzer.is_alive()
                data['sources']={k:v for k,v in self.server.sources.items() if k in data['projects']}
                data['governor']=self.state()
                data['processes']=self.server.processes
                data['sampling']=self.server.worker.is_alive()
                body,kind=json.dumps(data).encode(),'application/json'
            finally:
                db.close()
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def companion_loop(web):
    """Serve the model center alongside an older observer until it stops or upgrades."""
    scheduler = watch.Scheduler()
    web.companion = True
    web.timeout = 1
    try:
        while True:
            if time.monotonic() >= getattr(web,'next_check',0):
                web.next_check = time.monotonic()+10
                try:
                    with closing(http.client.HTTPConnection(HOST,PORT,timeout=2)) as conn:
                        conn.request('GET','/models')
                        if conn.getresponse().status!=404:
                            return
                    with closing(http.client.HTTPConnection(HOST,PORT,timeout=2)) as conn:
                        conn.request('GET','/governor')
                        status = json.load(conn.getresponse())
                    with closing(watch.knowledge.readonly(folder()/'resources.sqlite')) as db:
                        at,cpu,ram,disk,cargo,rust=db.execute(
                            'SELECT at,cpu,ram,io,cargo,rust FROM samples ORDER BY at DESC LIMIT 1').fetchone()
                    scheduler.check((cpu,ram,disk),[],status,cargo or rust or status.get('rows'),
                                    status.get('alive') and 0 <= time.time()-at < 20)
                except ConnectionRefusedError:
                    return
                except (OSError,sqlite3.Error,ValueError,TypeError,http.client.HTTPException):
                    scheduler.stop()
            web.handle_request()
    finally:
        scheduler.stop()


def preview(companion=False):
    class Preview(Local):
        def do_GET(self):
            if self.path=='/':
                self.send_response(302)
                self.send_header('Location',f'http://{HOST}:{PORT}/')
                self.end_headers()
                return
            if self.path not in ('/models','/models/data'):
                return self.send_error(404)
            return super().do_GET()

        def do_POST(self):
            if self.path not in ('/models/simulate','/models/pause'):
                return self.send_error(403)
            return super().do_POST()

    with HTTPServer((HOST,PORT+1 if companion else 0),Preview) as web:
        if companion:
            return companion_loop(web)
        print(f'http://{HOST}:{web.server_port}/models',flush=True)
        try:
            web.serve_forever()
        except KeyboardInterrupt:
            pass


def serve():
    import psutil  # Fail before binding if the optional dependency is missing.
    done = threading.Event()
    with HTTPServer((HOST,PORT),Local) as web:
        STOP.unlink(missing_ok=True)
        web.timeout=.5
        db = connect()
        web.sources={}
        projects.schema(db)
        web.registry = db
        web.dashboard = Dashboard(folder()/'dashboard.json',done)
        web.dashboard.remember(db)
        web.mode = web.dashboard.config['mode']
        web.cargo,web.rust_count = None,0
        web.processes = []
        web.load = None
        web.alerts = windows_features.Alerts()
        web.governor=Governor(psutil)
        web.worker=threading.Thread(target=sample_loop,args=(done,web),daemon=False)
        diagnostics.setup(db)
        changed={}
        web.sources.update(refresh(db,changed))
        web.dashboard.refresh_health(db,time.time())
        due=time.monotonic()+30
        web.analyzer=threading.Thread(target=diagnostics.background,args=(done,),daemon=True)
        web.analyzer.start()
        web.worker.start()
        scheduler = watch.Scheduler()
        next_check = 0
        try:
            while not STOP.exists():
                if time.monotonic()>=next_check:
                    next_check = time.monotonic()+5
                    try:
                        scheduler.tick(web)
                    except (OSError,subprocess.SubprocessError):
                        next_check += 300
                if time.monotonic()>=due:
                    if sum(p.stat().st_size for p in folder().glob('resources.sqlite*') if p.is_file())>=LIMIT:
                        raise SystemExit('Límite local alcanzado. Revisar almacenamiento.')
                    web.sources.update(refresh(db,changed))
                    web.dashboard.remember(db)
                    running = [r[0] for r in web.governor.status.get('rows',[])]
                    web.dashboard.refresh_health(db,time.time(),running)
                    due=time.monotonic()+30
                if not web.worker.is_alive():
                    web.alerts.check(None,None,{},False)
                elif web.load:
                    cpu,ram,rate = web.load
                    if cpu<80 and ram<85 and (rate or 0)<200 and not web.governor.status.get('memory_guard'):
                        web.dashboard.scan(db)
                web.handle_request()
        finally:
            done.set()
            scheduler.stop()
            web.worker.join(4)
            web.analyzer.join(5)
            db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['wait','add','list','refresh','report','serve','stop','remove','attempts','analyze','pause-analysis','resume-analysis'])
    parser.add_argument('root',nargs='?')
    parser.add_argument('--hours',type=int,default=2)
    parser.add_argument('--start',type=dt.datetime.fromisoformat)
    args = parser.parse_args()
    if args.action=='wait':
        import http.client
        db = connect()
        try:
            labels = {Path(root):label for root,label in db.execute('SELECT root,label FROM projects')}
        finally:
            db.close()
        cwd = Path.cwd().resolve()
        label = args.root or next((labels[p] for p in (cwd,*cwd.parents) if p in labels),None)
        if args.root and label not in labels.values():
            raise SystemExit('Proyecto sin registrar')
        deadline = time.monotonic()+120
        while time.monotonic()<deadline:
            conn = http.client.HTTPConnection(HOST,PORT,timeout=3)
            try:
                conn.request('GET','/governor')
                state=json.load(conn.getresponse())
            except (OSError,ValueError,http.client.HTTPException):
                raise SystemExit('Observador no disponible')
            finally:
                conn.close()
            if not state['alive'] or time.time()-state.get('at',0)>20:
                raise SystemExit('Sin muestra reciente')
            hold = label in state['holds'] if label and 'holds' in state else state['hold']
            if state['requested']==state['mode'] and (state['mode']=='observe' or not hold):
                return
            time.sleep(2)
        raise SystemExit('Carga sostenida, tarea aplazada')
    if args.action=='attempts':
        import sys
        from audit import attempts
        db=connect()
        try:
            attempts.ingest(db,json.load(sys.stdin))
        finally:
            db.close()
        return
    if args.action=='pause-analysis':
        return (folder()/'pause-analysis').touch()
    if args.action=='resume-analysis':
        return (folder()/'pause-analysis').unlink(missing_ok=True)
    if args.action=='analyze':
        db=connect()
        try:
            refresh(db)
            print(json.dumps(diagnostics.run(db,force=True),indent=2,ensure_ascii=False))
        finally:
            db.close()
        return
    if args.action=='serve':
        return serve()
    if args.action=='stop':
        return STOP.touch()
    db=connect()
    if args.action in ('add','remove') and not args.root:
        parser.error('Indica la carpeta')
    if args.action=='remove':
        from plugin.projects import schema, entry
        schema(db)
        entry(db,args.root,'remove')
        return
    if args.action=='add':
        register(db,args.root)
    if args.action in ('add','refresh'):
        result=refresh(db)
    elif args.action=='list':
        result=[r[0] for r in db.execute('SELECT label FROM projects')]
    else:
        if not 1<=args.hours<=744:
            parser.error('Entre 1 y 744 horas')
        if args.start:
            start=int(args.start.timestamp())
            result=report(db,start,start+args.hours*3600)
        else:
            result=period(db,args.hours)
    print(json.dumps(result,ensure_ascii=False,indent=2))
    db.close()
