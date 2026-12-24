from contextlib import closing
from datetime import date
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from audit import experiments as exp, policy, watch


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.b = policy.load()['budget']
        self.safe = dict(risk=False, busy=False, bounded=True)

    def test_quota(self):
        self.assertEqual(exp.allowance(self.b), (0,0))
        self.assertEqual(exp.allowance(self.b,**self.safe,surplus=True), (1,25000))
        self.assertEqual(exp.allowance(self.b,**self.safe,healthy_days=70), (5,250000))
        self.assertEqual(exp.allowance(self.b,**self.safe,quota=1000), (None,30))
        self.assertEqual(exp.allowance(self.b,**self.safe,quota=1000,surplus=True), (None,50))
        for key in self.safe:
            changed = dict(self.safe)
            changed[key] = not changed[key]
            self.assertEqual(exp.allowance(self.b,**changed), (0,0))

    def test_reservations(self):
        with closing(sqlite3.connect(':memory:')) as db:
            exp.setup(db)
            def reserve(k, n, **kw):
                return exp.reserve(db,k,'Anthropic',n,**self.safe,**kw)
            self.assertFalse(reserve('a',25001))
            self.assertTrue(reserve('a',25000))
            self.assertFalse(reserve('b',1))
            self.assertFalse(reserve('c',1,quota=10000,window='week'))
            with self.assertRaises(ValueError):
                exp.settle(db,'a',25001)
            self.assertFalse(reserve('b',1,healthy_days=28))
            exp.settle(db,'a',22000)
            self.assertFalse(reserve('b',1))
            self.assertTrue(exp.reserve(db,'d','Google',30,quota=1000,window='week',**self.safe))
            exp.settle(db,'d',29)
            self.assertFalse(exp.reserve(db,'e','Google',2,quota=1000,window='week',**self.safe))

    def test_resources(self):
        self.assertTrue(exp.ready((20,62,15),[],False,False))
        for load in [None,(10,10,None),(35,50,5),(10,85,3),(10,50,150)]:
            self.assertFalse(exp.ready(load,[],False,False))
        for args in [([],True,False),([],False,True),([dict(cpu=6)],False,False)]:
            self.assertFalse(exp.ready((10,20,10),*args))

    def test_probes(self):
        self.assertEqual(sum(r['checks'] for r in exp.preflight(policy.load())),8)
        self.assertFalse(exp.grade('E1',['cancelar']))
        self.assertFalse(exp.grade('E4',['correcto','correcto']))

    @patch('audit.watch.version',return_value='1.0.0')
    @patch('audit.watch.fetch',return_value=['claude-opus-5-6'])
    def test_daily(self, fetch, version):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def run(d):
                watch.collect(root,date(2026,12,d),notify=False)
                return watch.snapshot(root)
            watch.pause(root,True)
            self.assertTrue(run(21)['paused'])
            fetch.assert_not_called()
            watch.pause(root,False)
            self.assertEqual(len(run(21)['feeds']),3)
            run(21)
            self.assertEqual(fetch.call_count,3)
            fetch.side_effect=OSError()
            self.assertEqual(run(22)['feeds'][0]['state'],'Sin datos')
            fetch.side_effect=None
            fetch.return_value=['claude-opus-5-7']
            data=run(23)
            self.assertEqual(data['feeds'][0]['missing'],['claude-opus-5-6'])
            self.assertEqual(data['feeds'][0]['added'],['claude-opus-5-7'])
            self.assertEqual(len(data['reports']),1)
            self.assertEqual(len(run(28)['reports']),2)



class TrialTests(unittest.TestCase):
    def test_comparison(self):
        from audit.trials import compare, transition
        base=dict(accepted=True,quality=True,units=100,seconds=75,attempts=1,
                  profile='A',checks=['unit'])
        candidate=dict(base,profile='B',units=75)
        rows=[dict(project='Test',task=str(i),base='rev',category='web',unit='tokens',
                   baseline=base,candidate=candidate,controls=['unit']) for i in range(10)]
        report=compare(rows,risk='medio')
        self.assertEqual(report['consumption_pct'],-25)
        self.assertEqual(report['decision']['action'],'proponer')
        self.assertEqual(transition('pendiente',report['decision'])['stage'],'pendiente')
        self.assertEqual(transition('pendiente',report['decision'],True)['stage'],'piloto')
        candidate['attempts']=2
        report=compare(rows,risk='medio')
        self.assertEqual(transition('piloto',report['decision'],True)['future'],'anterior')
        candidate.update(attempts=1,units=122)
        self.assertEqual(compare(rows,risk='medio')['decision']['action'],'suspender')
        with self.assertRaises(ValueError):
            compare(rows+rows,risk='medio')
        candidate['accepted']=False
        with self.assertRaises(ValueError):
            compare(rows,risk='medio')
