from datetime import datetime
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from plugin.daily import measure
from plugin.progress import tasks


def spec(body,name='001-one'):
    return {name:tasks(body)}


class Daily(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        env=patch.dict(os.environ,LOCALAPPDATA=tmp.name)
        env.start()
        self.addCleanup(env.stop)
        self.midnight=datetime(2026,12,18).timestamp()

    def read(self,specs,seconds):
        return measure(self.root,specs,self.midnight+seconds)

    def test_calendar_reopen_duplicate_and_new(self):
        self.read(spec('- [x] T01\n- [ ] T02'),-15)
        s={**spec('- [ ] T01\n- [x] T02\n- [x] t02\n- [ ] T03'),
           **spec('- [x] T02','002-other')}
        d=self.read(s,120)
        self.assertEqual((d['done'],d['added'],d['reopened']),(2,2,1))
        self.assertFalse(d['estimated'])
        self.assertEqual(self.read(s,500),d)
        self.assertEqual(self.read(spec('- [x] T01\n- [ ] T02'),600)['done'],0)
        self.assertEqual(self.read(s,700)['done'],2)
        self.read(s,86400-30)
        self.assertEqual(self.read(s,86400+30)['done'],0)

    def test_partial_and_absent_tasks(self):
        self.assertIsNone(self.read({},1000))
        self.assertIsNone(self.read(spec('- [ ] T01'),1200)['done'])
        d=self.read(spec('- [x] T01'),1400)
        self.assertEqual(d['done'],1)
        self.assertTrue(d['partial'])
        self.assertTrue(d['estimated'])

    def test_tasks_without_id(self):
        self.read(spec('- [ ] Escribir guía'),-15)
        self.assertEqual(self.read(spec('- [x] Escribir guía'),120)['done'],1)
