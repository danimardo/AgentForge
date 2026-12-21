import unittest
from unittest.mock import Mock
from audit.governor import MemoryGuard, Governor
from audit.resources import failure_cost


class Prevention(unittest.TestCase):
    def test_recorded_peak_and_recovery(self):
        guard=MemoryGuard()
        for t,ram in [(0,64.6),(4,73.8)]:
            self.assertIsNone(guard.update(t,ram,85))
        self.assertEqual(guard.update(7,82.1,85),'RAM en ascenso rápido')
        self.assertEqual(guard.update(11,98.5,85),'RAM crítica')
        for t in (13,18,23):
            self.assertTrue(guard.update(t,50,85))
        self.assertIsNone(guard.update(28,50,85))

    def test_gap_and_low_available(self):
        guard=MemoryGuard()
        guard.update(0,65,85)
        guard.update(2,70,85)
        self.assertIsNone(guard.update(20,83,85))
        self.assertTrue(guard.update(21,83,85,1024**3))

    def test_preferred_and_max(self):
        gov=Governor(Mock())
        for mode,hold in [('interactive',True),('max',False)]:
            gov.tick(Mock(),10,96,0,[],mode,0,{'work':'preferred'})
            self.assertEqual(gov.status['hold'],hold)
            self.assertEqual(gov.status['holds'],['work'] if hold else [])

    def test_retries_match_and_exclude_red(self):
        rows=[dict(family='check',fingerprint=k,at=i,duration=2,wait=1,phase=p,code=code)
              for i,(k,p,code) in enumerate([('a','verificacion',1),('a','rojo',0),
                ('a','verificacion',1),('b','verificacion',0),('a','verificacion',0)])]
        self.assertEqual(failure_cost(rows)['check'],dict(total=4,failed=2,seconds=4,wait=2,repeated=1,recovered=2))
