"""Per-user sampler. Loopback GET only, no project mutations."""
import argparse
import sqlite3
import datetime as dt
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import threading
import time

from audit.resources import connect, register, report, ingest
from plugin.monitor import folder
from audit import diagnostics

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
                stamp = (Path(root)/'.local/arnes/ejecuciones-v2.csv').stat().st_mtime_ns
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


def sample_loop(done):
    import psutil as ps
    db = connect()
    proc = ps.Process()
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
        ram = ps.virtual_memory().percent
        names = [(p.info['name'] or '').lower().removesuffix('.exe') for p in ps.process_iter(['name'])]
        cargo,rust = names.count('cargo'),names.count('rustc')
        try:
            counters = ps.disk_io_counters()
            size = counters.read_bytes+counters.write_bytes if counters else None
        except (OSError,RuntimeError):
            size = None
        rate = round((size-disk)/elapsed/2**20,2) if size is not None and disk is not None and size>=disk else None
        disk = size
        delay = 2 if rust or cargo else 5 if cpu>=75 else 10
        try:
            with db:
                db.execute('INSERT OR IGNORE INTO samples VALUES(?,?,?,?,?,?,?,?,?)',
                           (time.time(),cpu,ram,rate,cargo,rust,
                            round(proc.cpu_percent()/(ps.cpu_count() or 1),2),
                            round(proc.memory_info().rss/2**20,1),round(elapsed,3)))
        except sqlite3.OperationalError as exc:
            if not busy(exc):
                raise
    db.close()


class Local(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(2)
        super().setup()

    def log_message(self,*args):
        pass

    def do_GET(self):
        if self.headers.get('Host')!='%s:%s'%self.server.server_address:
            return self.send_error(403)
        if self.path=='/':
            body,kind = PAGE.read_bytes(),'text/html'
        elif self.path in ('/data/2','/data/24','/data/168'):
            db = connect()
            try:
                data = period(db,int(self.path.split('/')[-1]))
                for label,info in data['projects'].items():
                    info['diagnostics']=diagnostics.latest(db,label)
                data['analysis']=not (folder()/'pause-analysis').exists() and self.server.analyzer.is_alive()
                data['sources']={k:v for k,v in self.server.sources.items() if k in data['projects']}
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


def serve():
    import psutil  # Fail before binding if the optional dependency is missing.
    done = threading.Event()
    with HTTPServer((HOST,PORT),Local) as web:
        STOP.unlink(missing_ok=True)
        web.timeout=.5
        db = connect()
        web.sources={}
        web.worker=threading.Thread(target=sample_loop,args=(done,),daemon=True)
        web.worker.start()
        diagnostics.setup(db)
        changed={}
        web.sources.update(refresh(db,changed))
        due=time.monotonic()+30
        web.analyzer=threading.Thread(target=diagnostics.background,args=(done,),daemon=True)
        web.analyzer.start()
        try:
            while not STOP.exists():
                if time.monotonic()>=due:
                    if sum(p.stat().st_size for p in folder().glob('resources.sqlite*') if p.is_file())>=LIMIT:
                        raise SystemExit('Límite local alcanzado. Revisar almacenamiento.')
                    web.sources.update(refresh(db,changed))
                    due=time.monotonic()+30
                web.handle_request()
        finally:
            done.set()
            web.worker.join(4)
            web.analyzer.join(5)
            db.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action',choices=['add','list','refresh','report','serve','stop','remove','attempts','analyze','pause-analysis','resume-analysis'])
    parser.add_argument('root',nargs='?')
    parser.add_argument('--hours',type=int,default=2)
    parser.add_argument('--start',type=dt.datetime.fromisoformat)
    args = parser.parse_args()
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
