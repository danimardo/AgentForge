"""Fixed public sources only. No project data in requests, no execution of remote content."""
from contextlib import closing
from datetime import date, datetime, timedelta
import json
import re
import sqlite3
import subprocess
import sys
import time
from urllib.request import urlopen

from audit import experiments, knowledge, policy, windows_features
from plugin.monitor import folder

FEEDS = {
    'Anthropic': ('https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md',
                  r'claude-(?:opus|sonnet|haiku)-\d+-\d+'),
    'OpenAI': ('https://developers.openai.com/api/docs/models',
               r'gpt-\d+(?:\.\d+)?-[a-z]{3,20}'),
    'Google': ('https://antigravity.google/docs/cli/headless/',
               r'gemini-(?:\d+(?:\.\d+)?-)?[a-z]{3,20}(?=-(?:low|medium|high|xhigh)\b)')
}
TOOLS = {'Anthropic':'claude.exe','OpenAI':'codex.exe','Google':'agy.exe'}


def pause(root, value):
    path = root/'pause-experiments'
    if value is True:
        path.touch()
    elif value is False:
        path.unlink(missing_ok=True)
    else:
        raise ValueError('Pausa inválida')


def fetch(provider):
    url, pattern = FEEDS[provider]
    with urlopen(url,timeout=8) as response:
        if response.url != url:
            raise ValueError('Redirección inesperada')
        text = response.read(4_000_001)
    if len(text)>4_000_000:
        raise ValueError('Respuesta excesiva')
    found = sorted(set(re.findall(r'\b'+pattern+r'(?![\w.-])' if provider!='Google'
                                  else r'\b'+pattern,text.decode('utf8'))))
    if not 0 < len(found) <= 150:
        raise ValueError('Fuente sin identificadores verificables')
    return found


def version(provider):
    try:
        run = subprocess.run([TOOLS[provider],'--version'],capture_output=True,timeout=6,
                             creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
        match = re.search(rb'\b\d+\.\d+\.\d+\b',run.stdout[:500])
        if match:
            return match.group().decode()
    except (OSError,subprocess.SubprocessError):
        pass
    return 'Sin datos'


def events(root, p):
    """Keep only aggregated project labels and failure counts for case design."""
    path = root/'resources.sqlite'
    if not path.exists():
        return []
    with closing(knowledge.readonly(path)) as db:
        cutoff = time.time()-7*86400
        output = []
        for project in p['projects']:
            if project['name']=='Laboratorio':
                continue
            rows = dict(db.execute("""SELECT family,count(*) FROM runs WHERE project=?
                AND phase='verificacion' AND code!=0 AND at>=? GROUP BY family""",
                (project['name'],cutoff)))
            output.append(dict(project=project['name'], failures=sum(rows.values()),
                               recipes={k:rows[k] for k in experiments.RECIPES if k in rows}))
        return output



def snapshot(root):
    result = dict(paused=(root/'pause-experiments').exists(), feeds=[], reports=[], cases=[], recipes=[],
                  gate='Sin adaptador con límite de consumo verificable. Llamadas bloqueadas.')
    path = root/'experiments.sqlite'
    if not path.exists():
        return result
    try:
        with closing(knowledge.readonly(path)) as db:
            for name in FEEDS:
                row = db.execute('SELECT payload FROM feeds WHERE provider=? ORDER BY day DESC LIMIT 1',
                                 (name,)).fetchone()
                if row:
                    result['feeds'].append(json.loads(row[0]))
            for raw, in db.execute('SELECT payload FROM reports ORDER BY week DESC LIMIT 8'):
                result['reports'].append(json.loads(raw))
            result['cases'] = [dict(project=k, failures=n, day=d) for k,n,d in db.execute(
                'SELECT project,failures,day FROM candidates ORDER BY day DESC')]
            for project,family,count,day in db.execute(
                    'SELECT project,family,failures,day FROM library ORDER BY day DESC, failures DESC'):
                if family in experiments.RECIPES:
                    title,check = experiments.RECIPES[family]
                    result['recipes'].append(dict(project=project,family=family,failures=count,
                                                  day=day,title=title,check=check))
    except (sqlite3.Error,ValueError):
        result['gate'] = 'Historial no disponible. Llamadas bloqueadas.'
    return result


def collect(root, today=None, notify=True):
    today = today or date.today()
    day = today.isoformat()
    week = (today-timedelta(days=today.weekday())).isoformat()
    p = policy.load()
    paused = root/'pause-experiments'
    with closing(sqlite3.connect(root/'experiments.sqlite')) as db:
        experiments.setup(db)
        db.executescript("""
        CREATE TABLE IF NOT EXISTS feeds(provider TEXT,day TEXT,payload TEXT,PRIMARY KEY(provider,day));
        CREATE TABLE IF NOT EXISTS reports(week TEXT PRIMARY KEY,payload TEXT);
        CREATE TABLE IF NOT EXISTS library(project TEXT,family TEXT,failures INTEGER,day TEXT,
            PRIMARY KEY(project,family));
        CREATE TABLE IF NOT EXISTS candidates(project TEXT PRIMARY KEY,failures INTEGER,day TEXT);
        """)
        for provider in FEEDS:
            if paused.exists():
                return
            if db.execute('SELECT 1 FROM feeds WHERE provider=? AND day=?',(provider,day)).fetchone():
                continue
            prev = db.execute('SELECT payload FROM feeds WHERE provider=? ORDER BY day DESC',(provider,))
            old = next((r for raw, in prev if (r:=json.loads(raw))['ids']),None)
            try:
                ids = fetch(provider)
            except (OSError,ValueError):
                ids = []
            added = sorted(set(ids)-set(old['ids'])) if old and ids else []
            missing = sorted(set(old['ids'])-set(ids)) if old and ids else []
            affected = [r['name'] for r in p['projects'] if provider in r['providers']
                        and r['name']!='Laboratorio']
            state = ('Sin datos' if not ids else 'Primera lectura' if not old else
                     'Revisar cambios' if added or missing else 'Sin cambios')
            record = dict(provider=provider,day=day,ids=ids,added=added,missing=missing,
                          tool=version(provider),state=state,projects=affected,
                          url=FEEDS[provider][0])
            with db:
                db.execute('INSERT INTO feeds VALUES(?,?,?)',(provider,day,json.dumps(record)))
            known = {m['id'] for m in p['catalog'] if m['provider']==provider}
            if notify and known.intersection(missing):
                windows_features._notify('AgentForge · Revisar catálogo',
                    provider+' dejó de mencionar un modelo conocido. Verificar disponibilidad.')
        if paused.exists():
            return
        try:
            candidates = events(root,p)
        except sqlite3.Error:
            candidates = None
        with db:
            for r in candidates or []:
                for family,count in r['recipes'].items():
                    db.execute('INSERT OR REPLACE INTO library VALUES(?,?,?,?)',
                               (r['project'],family,count,day))
                if r['failures']:
                    db.execute('INSERT OR REPLACE INTO candidates VALUES(?,?,?)',
                               (r['project'],r['failures'],day))
        if not db.execute('SELECT 1 FROM reports WHERE week=?',(week,)).fetchone():
            end = today.isoformat()
            start = (today-timedelta(days=7)).isoformat()
            changes = [json.loads(raw) for raw, in db.execute(
                'SELECT payload FROM feeds WHERE day>? AND day<=?',(start,end))]
            trials = db.execute('SELECT count(*) FROM reservations WHERE day>? AND day<=? AND used IS NOT NULL',
                                (start,end)).fetchone()[0]
            report = dict(day=day, fromExclusive=start,
                          new=sum(len(r['added']) for r in changes),
                          unavailable=sum(not r['ids'] for r in changes),
                          failures=None if candidates is None else sum(r['failures'] for r in candidates),
                          trials=trials, checks=list(experiments.preflight(p)))
            with db:
                db.execute('INSERT INTO reports VALUES(?,?)',(week,json.dumps(report)))
            if notify:
                windows_features._notify('AgentForge · Informe semanal',
                    f"{trials} ensayos conciliados. {report['new']} identificadores nuevos. Ver Centro de modelos.")


class Scheduler:
    """One low-priority child, with an independent timeout and no persistent service."""
    def __init__(self):
        self.child = None
        self.last = None
        self.started = 0

    def stop(self):
        if self.child and self.child.poll() is None:
            try:
                self.child.terminate()
                self.child.wait(timeout=3)
            except (OSError,subprocess.TimeoutExpired):
                return
        self.child = None

    def tick(self, web):
        self.check(web.load,web.processes,web.governor.status,
                   web.rust_count or getattr(web,'building',False),web.worker.is_alive())

    def check(self, load, processes, status, building, alive):
        now = datetime.now()
        safe = (not (folder()/'pause-experiments').exists() and alive
                and 0 <= time.time()-status.get('at',0) < 20 and not status.get('hold',True)
                and experiments.ready(load,processes,status.get('memory_guard'),building,now.hour<7))
        if self.child:
            if self.child.poll() is None:
                if not safe or time.monotonic()-self.started>120:
                    self.stop()
                return
            if self.child.returncode==0:
                self.last = now.date()
            self.child = None
        if safe and self.last!=now.date() and (not self.started or time.monotonic()-self.started>300):
            self.started = time.monotonic()
            flags = getattr(subprocess,'CREATE_NO_WINDOW',0)|getattr(subprocess,'BELOW_NORMAL_PRIORITY_CLASS',0)
            self.child = subprocess.Popen([sys.executable,'-I',str(policy.ROOT/'agentforge.py'),'monitor-models'],
                cwd=policy.ROOT,creationflags=flags,stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


if __name__ == '__main__':
    collect(folder())
