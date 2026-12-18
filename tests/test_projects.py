import concurrent.futures
import os
import json
import sys
import time
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audit import resources
from plugin import projects as p


class Projects(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        m=patch.object(resources,'folder',return_value=self.root)
        m.start()
        self.addCleanup(m.stop)
        self.db=resources.connect()
        self.addCleanup(self.db.close)
        self.project=self.root/'App'
        self.project.mkdir()
        (self.project/'.specify').mkdir()
        p.schema(self.db)

    def test_existing_registry_and_config(self):
        self.db.execute('INSERT INTO projects VALUES(?,?)',(str(self.project),'Existing'))
        self.db.commit()
        p.schema(self.db)
        sub=self.project/'src-tauri'
        sub.mkdir()
        info=p.entry(self.db,sub,'init')
        self.assertEqual(info['label'],'Existing')
        self.assertIn('Tauri',info['tech'])
        p.entry(self.db,sub,'config',False)
        self.assertFalse(p.entry(self.db,self.project)['events'])
        self.assertEqual(len(list(self.db.execute('SELECT * FROM projects'))),1)

    def test_exclusion_and_homonym(self):
        other=self.root/'other'/'App'
        other.mkdir(parents=True)
        (other/'wails.json').touch()
        a=p.entry(self.db,self.project,'init')
        p.entry(self.db,self.project,'exclude')
        self.assertEqual(list(self.db.execute('SELECT * FROM projects')),[])
        with self.assertRaises(ValueError):
            p.entry(self.db,self.project,'init')
        b=p.entry(self.db,other,'init')
        self.assertNotEqual(a['label'],b['label'])
        self.assertEqual([x['root'] for x in p.discover(self.db,self.root,2)],[str(other)])
        self.assertEqual(p.entry(self.db,self.project,'enable')['label'],a['label'])
        self.assertEqual(p.entry(self.db,other,'remove')['state'],'inactive')
        self.assertFalse(p.entry(self.db,other)['events'])

    def test_worktree_and_concurrent_sessions(self):
        def git(*args):
            subprocess.run(['git','-C',str(self.project),*args],capture_output=True,check=True)
        git('init','-q')
        git('-c','user.name=Test','-c','user.email=test@example.invalid',
            '-c','commit.gpgsign=false','commit','--allow-empty','-m','test')
        wt=self.root/'different-name'
        git('worktree','add','--detach',str(wt))
        self.assertEqual(p.identify(wt),(self.project,True))
        def register(path):
            db=resources.connect()
            try:
                return resources.register(db,path)['label']
            finally:
                db.close()
        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            self.assertEqual(list(pool.map(register,[wt,self.project])),['App','App'])
        self.assertEqual(self.db.execute('SELECT count(*) FROM projects').fetchone()[0],1)

    def test_scan_is_read_only(self):
        for name in ['node_modules','.local','dist']:
            (self.root/name).mkdir()
            (self.root/name/'Cargo.toml').touch()
        self.assertEqual(list(p.discover(self.db,self.root,0)),[])
        self.assertEqual([x['label'] for x in p.discover(self.db,self.root,1)],['App'])
        self.assertFalse(list(self.db.execute('SELECT * FROM catalog')))
        with self.assertRaises(ValueError):
            list(p.discover(self.db,self.root,5))
    def test_isolated_plugin_honors_pause(self):
        repo=Path(__file__).resolve().parents[1]
        env=dict(os.environ,LOCALAPPDATA=str(self.root/'private'))
        code=[sys.executable,'-I','-S']
        def run(script,*args,data=None):
            return subprocess.check_output(code+[str(repo/script),*args],env=env,
                input=json.dumps(data).encode(),cwd=self.project,timeout=10)
        run('agentforge.py','init')
        metadata=json.loads(run('plugin/projects.py','inspect',data=dict(root=str(self.project))))
        self.assertEqual(metadata['state'],'active')
        def send(key):
            send_time=int(time.time()*1000)
            event=dict(id=key,session='test',kind='turn',project='wrong-name',start=send_time,finish=send_time)
            run('plugin/monitor.py','events',data=dict(root=str(self.project),events=[event]))
        send('first')
        run('agentforge.py','projects','config','--events','off')
        send('second')
        run('agentforge.py','projects','exclude')
        send('third')
        db=sqlite3.connect(self.root/'private/AgentForge/monitor.sqlite')
        try:
            self.assertEqual([json.loads(r[0])['project'] for r in db.execute('SELECT data FROM events')],['App'])
        finally:
            db.close()
