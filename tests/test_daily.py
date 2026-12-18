from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from plugin.daily import measure, snapshot
from plugin.progress import summarize


def spec(body,name='001-one'):
    return dict(name=name,**summarize(body))


class Daily(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,LOCALAPPDATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.midnight=datetime(2026,12,18).timestamp()

    def read(self,specs,seconds,shared=True):
        return measure(self.root,specs,shared,self.midnight+seconds)

    def test_calendar_reopen_duplicate_and_new(self):
        self.read([spec('- [x] T01\n- [ ] T02')],-15)
        s=[spec('- [ ] T01\n- [x] T02\n- [x] t02\n- [ ] T03'),
           spec('- [x] T02','002-other')]
        d=self.read(s,120)
        self.assertEqual((d['done'],d['added'],d['reopened']),(2,2,1))
        self.assertFalse(d['estimated'])
        self.assertEqual(self.read(s,500),d)
        self.assertEqual(self.read([spec('- [x] T01\n- [ ] T02')],600)['done'],0)
        self.assertEqual(self.read(s,700)['done'],2)
        self.assertIsNone(self.read(s,701,False)['done'])
        self.read(s,86400-30)
        self.assertEqual(self.read(s,86400+30)['done'],0)

    def test_partial_and_absent_tasks(self):
        self.assertIsNone(self.read([],1000))
        self.assertIsNone(self.read([spec('- [ ] T01')],1200)['done'])
        d=self.read([spec('- [x] T01')],1400)
        self.assertEqual(d['done'],1)
        self.assertTrue(d['partial'])
        self.assertTrue(d['estimated'])
        self.assertIsNone(snapshot([dict(name='x',error='no data')]))

    def test_history(self):
        path=self.root/'.local/progreso/history.jsonl'
        path.parent.mkdir(parents=True)
        record=dict(timestamp='2026-12-17T22:00:00',totalCompleted=1,
                    phases={'001-one':dict(completed=1,completedIds=['T01'])})
        path.write_text(json.dumps(record)+'\n{broken\n',encoding='utf8')
        with patch('plugin.daily.refine',return_value=False):
            info=self.read([spec('- [x] T01\n- [x] T02')],500)
        self.assertEqual(info['done'],1)
        self.assertIsNone(info['added'])
        self.assertTrue(info['estimated'])
        self.assertEqual(info['source'],'progreso.ps1')
    def test_git_refines_without_duplicate_marks(self):
        path=self.root/'.local/progreso/history.jsonl'
        path.parent.mkdir(parents=True)
        record=dict(timestamp='2026-12-17T17:00:00',totalCompleted=1,
                    phases={'001-one':dict(completed=1,completedIds=['T01'])})
        path.write_text(json.dumps(record),encoding='utf8')
        change='a'*40
        log=f':{change}\n\nspecs/001-one/tasks.md\n'.encode()
        with patch('plugin.progress.git',return_value=log),patch('plugin.progress.blobs',
                return_value=[(change+':specs/001-one/tasks.md','- [x] T01\n- [x] T02')]):
            info=self.read([spec('- [x] T01\n- [x] T02\n- [x] T03')],500)
        self.assertEqual(info['done'],1)
        self.assertEqual(info['source'],'progreso.ps1 + Git')
