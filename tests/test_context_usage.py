import json
import sqlite3
import time
import unittest
from unittest.mock import patch

from audit import context_usage, observer
from plugin import monitor


class Context(unittest.TestCase):
    def test_scoped(self):
        r=dict(project='x',session='demo',batch=1,document=2,agent='A1',
               category='spec',size=80,partial=False,role='Implementador')
        rows=[r,r,dict(r,agent='A2'),dict(r,agent='A3',partial=True),
              dict(r,batch=2),dict(r,project='y'),dict(r,category='mensaje',size=None)]
        result=context_usage.summarize(rows,'x')
        self.assertEqual((result['shared'],result['exclusive']),(1,1))
        self.assertEqual(result['rows'][1][2:],[5,1,1,1,0,100])
        self.assertIsNone(result['rows'][0][-1])

    def test_storage(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE state(k TEXT PRIMARY KEY,v TEXT)')
        now=int(time.time())
        row=dict(kind='context',id='private',session='private',project='x',agent='A1',
                 document=1,batch=1,category='spec',size=42,finish=now*1000,
                 role='private',path='private',text='private')
        monitor.save_events(db,[row,row])
        self.assertNotIn('private',db.execute('SELECT data FROM context_events').fetchone()[0])
        self.assertEqual(context_usage.load(db,'x',now,now+1)['exclusive'],1)
        self.assertEqual(db.execute('SELECT count(*) FROM events').fetchone()[0],0)
        db.execute('INSERT OR REPLACE INTO state VALUES(?,?)',('settings',json.dumps({'days':0})))
        monitor.save_events(db,[row])
        self.assertIsNone(context_usage.load(db,'x',now,now+1))

    def test_busy_retry(self):
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE projects(root,label)')
        db.execute("INSERT INTO projects VALUES('.','demo')")
        db.commit()
        exc=sqlite3.OperationalError('busy')
        exc.sqlite_errorcode=sqlite3.SQLITE_BUSY
        with patch.object(observer,'ingest',side_effect=[exc,{'status':'ok'}]):
            self.assertIn('aplazada',observer.refresh(db)['demo']['status'])
            self.assertEqual(observer.refresh(db)['demo']['status'],'ok')
