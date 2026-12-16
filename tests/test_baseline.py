import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from audit.baseline import family, windows, summarize, p95
from audit.demo import run


class AuditTests(unittest.TestCase):
    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as folder:
            out=Path(folder)
            run(out)
            data=json.loads((out/'baseline.json').read_text(encoding='utf-8'))
            self.assertEqual((data['latest'], data['naive'], data['sql_agents']), (2,3,2))
            self.assertEqual(data['v2']['excluded'],1)
            self.assertEqual(data['v2']['stats']['total']['wait_over_run'],1)
            self.assertEqual(data['v2']['stats']['fase/rojo']['nonzero'],1)
            self.assertIn('20 / 30',(out/'resumen.md').read_text(encoding='utf-8'))
            self.assertNotIn('cargo nextest run',str(data))
            self.assertEqual(len(json.loads((out/'inventory.json').read_text(encoding='utf-8'))),4)

    def test_overlap_within_session_only(self):
        t=datetime(2026,1,1)
        def sec(n):
            return t+timedelta(seconds=n)
        self.assertEqual(windows([('s',t,sec(3)),('s',sec(2),sec(5)),('b',t,sec(5))]),{1:9,2:1})
        with self.assertRaises(ValueError):
            windows([('s',sec(2),t)])

    def test_no_invented_compilation(self):
        row=dict(espera_s='0',duracion_s='3',codigo='0')
        result=summarize([row,dict(row,compilacion_s='5'),dict(row,compilacion_s='0')])
        self.assertEqual((result['paired'],result['invalid'],result['paired_time']),(1,1,3))

    def test_percentile(self):
        self.assertEqual(p95(list(range(1,101))),95)
        self.assertIsNone(p95([]))

    def test_compound(self):
        self.assertEqual(family('cargo fmt; cargo nextest run'),'multiple')
        self.assertEqual(family('cargo test --test script_versions'),'test')
