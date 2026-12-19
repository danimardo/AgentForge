import unittest
from audit import teams, trace
from audit.trace_demo import example


class Teams(unittest.TestCase):
    def test_overlap(self):
        row=dict(project='demo',kind='turn',start=1,finish=7,parallel=0,output=8)
        d=teams.summarize([row,dict(row,start=4,finish=9,parallel=None),
                           dict(row,project='other'),dict(row,kind='check')],'demo',2,8)
        self.assertEqual(d['levels'],[[-1,1,None,8,None,None],[0,1,None,8,None,None]])
        self.assertEqual(d['timing']['union_ms'],6)
        self.assertEqual(d['timing']['simultaneous_ms'],3)

    def test_pair(self):
        events=example()
        a=trace.analyze(events)['attempts'][0]
        self.assertEqual(a['closed_ms'],10000)
        b=dict(a,wall_ms=8000,executions=[dict(a['executions'][0],ref=x) for x in ('b','c')],
               agent_intervals={'peak':2},tokens=dict(a['tokens'],output_billed=10))
        self.assertEqual(teams.pairs([a,b,b]),[[2,1,1000,0,0,0,0,0,5]])
        for mismatch in [dict(task='other'),dict(base='b'*40),dict(complete=False),
                         dict(decision='pendiente'),dict(checks=[]),dict(executions=a['executions'])]:
            self.assertEqual(teams.pairs([a,dict(b,**mismatch)]),[])

    def test_empty(self):
        self.assertFalse(teams.summarize([], 'demo', 1, 2)['levels'])
