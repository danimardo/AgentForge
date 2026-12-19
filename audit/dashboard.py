"""Local dashboard preferences, discovery and live project health."""
import json
import os
from pathlib import Path
import sqlite3
import stat
import threading
import time

from audit import windows_features
from plugin import projects
from plugin.monitor import folder

DAY = 86400
ROOTS = ['Z:/', 'F:/Apps']
SKIP = projects.SKIP | {'temp','tmp','cache','out','coverage','obj','bin',
                        'windows','system volume information','program files','programdata',
                        'program files (x86)','users','recovery'}


def preferences(path):
    if not path.exists():
        return dict(mode='observe', roots=[str(Path(p)) for p in ROOTS],
                    ignored=[], pins=[], priorities={}, since={})
    return json.loads(path.read_text(encoding='utf8'))


def effective(config, label, now):
    setting = config['priorities'].get(label)
    if setting and (not setting['expires'] or setting['expires'] > now):
        return setting
    return dict(priority='normal',expires=None)


def clean_roots(roots):
    if not isinstance(roots,list) or len(roots)>32:
        raise ValueError('Indica hasta 32 carpetas.')
    result = []
    for value in roots:
        if not isinstance(value,str) or not Path(value).is_absolute() or '\0' in value:
            raise ValueError('Se requiere una ruta absoluta por carpeta.')
        path = str(Path(os.path.abspath(value)))
        if path not in result:
            result.append(path)
    return result


def linked(path):
    data = path.lstat()
    return stat.S_ISLNK(data.st_mode) or bool(getattr(data,'st_file_attributes',0) & 0x400)


def search(roots, excluded, stop):
    """Do not open project files or launch Git during background discovery."""
    found, failed = set(), []
    for value in roots:
        base = Path(value)
        try:
            if linked(base) or base.resolve(strict=True)!=base or not base.is_dir():
                raise OSError()
            todo = [(base,0)]
            while todo and not stop.is_set():
                path, depth = todo.pop()
                if path in excluded:
                    continue
                try:
                    if depth and ((path/'.git').exists() or projects.technologies(path)):
                        found.add(str(path))
                        continue
                    if depth<2:
                        for item in path.iterdir():
                            if stop.is_set():
                                break
                            if item.name.startswith(('.','$')) or item.name.lower() in SKIP:
                                continue
                            try:
                                if not linked(item) and item.is_dir():
                                    todo.append((item,depth+1))
                            except OSError:
                                continue
                except OSError:
                    if depth==0:
                        failed.append(value)
        except (OSError, RuntimeError):
            failed.append(value)
    return sorted(found,key=str.casefold), failed


class Dashboard:
    def __init__(self, path, done):
        self.path = path
        self.config = preferences(path)
        self.done = done
        self.found = []
        self.scanning = False
        self.scanned = None
        self.warning = ''
        self.due = 0
        self.health = {}

    def save(self, **updates):
        config = {**self.config, **updates}
        tmp = self.path.with_suffix('.tmp')
        tmp.write_text(json.dumps(config,ensure_ascii=False),encoding='utf8')
        tmp.replace(self.path)
        self.config = config

    def scan(self, db, force=False):
        if self.scanning or (not force and time.time()<self.due):
            return
        roots = self.config['roots']
        excluded = {Path(r) for r, in db.execute('SELECT root FROM catalog')}
        excluded.update(map(Path,self.config['ignored']))
        self.scanning = True
        def run():
            try:
                found, failed = search(roots,excluded,self.done)
                if roots == self.config['roots']:
                    self.found = found
                    self.warning = 'Sin acceso a '+', '.join(failed) if failed else ''
                    self.scanned = time.time()
                    self.due = self.scanned + 6*3600
            except Exception:
                self.warning = 'Exploración interrumpida. Se reintentará en diez minutos.'
                self.due = time.time()+600
            finally:
                self.scanning = False
        threading.Thread(target=run,daemon=True,name='agentforge-discovery').start()

    def candidates(self, db):
        excluded = {Path(r) for r, in db.execute('SELECT root FROM catalog')}
        excluded.update(map(Path,self.config['ignored']))
        return [r for r in self.found if Path(r) not in excluded]

    def settings(self, db):
        return dict(roots=self.config['roots'],ignored=self.config['ignored'],
                    candidates=self.candidates(db),scanning=self.scanning,scanned=self.scanned,
                    warning=self.warning,startup=windows_features.startup_enabled())

    def change(self, db, data):
        if not isinstance(data,dict):
            raise ValueError('Solicitud no válida.')
        action = data.get('action')
        label = data.get('project')
        if action in ('priority','pin'):
            if not isinstance(label,str) or not db.execute('SELECT 1 FROM projects WHERE label=?',(label,)).fetchone():
                raise ValueError('Proyecto sin registrar.')
        if action=='priority':
            priority,hours = data.get('priority'),data.get('hours')
            if priority not in ('normal','preferred','background') or type(hours)!=int or hours not in (0,1,2,4,8):
                raise ValueError('Prioridad o duración no válida.')
            value = dict(priority=priority,expires=time.time()+hours*3600 if hours and priority!='normal' else None)
            self.save(priorities={**self.config['priorities'],label:value})
        elif action=='reset':
            self.save(priorities={})
        elif action=='pin' and isinstance(data.get('pinned'),bool):
            pins = set(self.config['pins'])
            (pins.add if data['pinned'] else pins.discard)(label)
            self.save(pins=sorted(pins))
        elif action=='startup' and isinstance(data.get('enabled'),bool):
            windows_features.set_startup(data['enabled'])
        elif action=='roots':
            self.save(roots=clean_roots(data.get('roots')))
            self.found,self.due,self.scanned,self.warning = [],0,None,''
        elif action=='scan':
            self.scan(db,True)
        elif action=='restore' and data.get('path') in self.config['ignored']:
            path = data['path']
            self.save(ignored=[r for r in self.config['ignored'] if r!=path])
            self.due = 0
        elif action in ('monitor','ignore') and data.get('path') in self.candidates(db):
            path = data['path']
            if action=='ignore':
                self.save(ignored=self.config['ignored']+[path])
            else:
                root = Path(path)
                if root.resolve(strict=True)!=root or linked(root) or projects.identify(root)[0]!=root:
                    raise ValueError('La carpeta ha cambiado. Vuelve a buscar.')
                projects.entry(db,path,'init')
                self.remember(db)
        else:
            raise ValueError('Acción no válida o proyecto ya actualizado.')

    def remember(self, db):
        since = self.config['since']
        new = {name:time.time() for name, in db.execute('SELECT label FROM projects') if name not in since}
        if new:
            self.save(since={**since,**new})

    def overview(self, label, info, now):
        last, count = self.health.get(label,(None,0))
        pinned = label in self.config['pins']
        inactive = not pinned and now-(last or self.config['since'].get(label,now))>=14*DAY
        status = 'red' if count>=2 else 'orange' if count else 'green' if last and now-last<=1800 else 'gray'
        groups = info.get('tokens',{}).values()
        calls = sum(g['calls'] for g in groups)
        tokens = None
        if calls and all(g.get(k+'_n')==g['calls'] for g in groups for k in ('input','output')):
            tokens = sum(g['input']+g['output'] for g in groups)
        return dict(status=status,last=last,inactive=inactive,pinned=pinned,
                    tokens=tokens,calls=calls,failures=info.get('failed',0),
                    **effective(self.config,label,now))

    def refresh_health(self, db, now, running=()):
        """Summarise the live state independently of the selected history window."""
        latest = dict(db.execute('SELECT project,MAX(at+duration) FROM runs WHERE at+duration<=? GROUP BY project',(now,)))
        path = folder()/'monitor.sqlite'
        if path.is_file():
            try:
                monitor = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True,timeout=.25)
                try:
                    for label, stamp in monitor.execute("""
                            SELECT json_extract(data,'$.project'),MAX(at) FROM events
                            WHERE at<=? AND json_valid(data) GROUP BY 1""",(now,)):
                        latest[label] = max(latest.get(label,0), stamp)
                finally:
                    monitor.close()
            except sqlite3.Error:
                pass
        for label in running:
            latest[label] = now
        failed = {}
        for label, key, code in db.execute("""SELECT project,fingerprint,code FROM runs
                WHERE phase='verificacion' AND at>=? AND at+duration<=?
                ORDER BY at+duration, at, rowid""",(now-DAY,now)):
            group = failed.setdefault(label,{})
            group[key] = group.get(key,0)+1 if code else 0
        health = {}
        for name, in db.execute('SELECT label FROM projects'):
            last = max(self.health.get(name,(None,0))[0] or 0, latest.get(name,0))
            health[name] = (last or None,max(failed.get(name,{}).values(),default=0))
        self.health = health
