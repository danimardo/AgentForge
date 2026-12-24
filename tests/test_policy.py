import tempfile
import unittest
from pathlib import Path

from audit import policy


class Selection(unittest.TestCase):
    def setUp(self):
        self.p = policy.load()
        self.p['expires'] = '9999-12-31'

    def run_case(self, project='Documentalia', task='implementacion', **values):
        return policy.simulate(dict(project=project,task=task,**values), self.p)

    def test_document(self):
        p = policy.load()
        self.assertEqual(len(p['decisions']),30)
        self.assertEqual(policy.render(p),policy.DOC.read_text(encoding='utf8'))

    def test_fail_closed(self):
        for inputs in [dict(provider='Google'),dict(provider='OpenAI'),dict(failures='2+'),
                       dict(capacity='agotada'),dict(capacity='desconocida'),
                       dict(project='RealTime-Translate',provider='OpenAI',task='revision')]:
            r = self.run_case(**inputs)
            self.assertTrue(r['blocked'])
            self.assertFalse(r['team'] or r['alternatives'])
        self.p['expires']='2000-01-01'
        self.assertTrue(self.run_case()['blocked'])

    def test_risk(self):
        r = self.run_case(project='license-server',risk='trivial',reversal='irreversible')
        self.assertEqual(r['risk'],'crítico')
        self.assertEqual([a['model'] for a in r['team']],['claude-sonnet-5-6','claude-opus-5-6'])
        self.assertEqual(self.run_case()['team'][0]['effort'],'medium')

    def test_small(self):
        r = self.run_case(task='pruebas',scope='puntual',risk='bajo',difficulty='baja')
        self.assertEqual(r['team'][0]['model'],'claude-haiku-5-5')
        self.assertEqual(self.run_case(task='pruebas')['team'][0]['model'],'claude-sonnet-5-6')

    def test_invalid(self):
        for d in [None, [], {}, dict(project='Laboratorio',task='revision',risk='?')]:
            with self.assertRaises(ValueError):
                policy.simulate(d,self.p)

    def test_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'missing'
            rows = policy.comparisons(self.p,path)
            self.assertFalse(path.exists())
            self.assertEqual(rows[0]['pairs'],'Sin datos')


class Pilot(unittest.TestCase):
    def action(self, **kw):
        from audit.pilot import evaluate
        return evaluate(**dict(dict(risk='medio',pairs=10,quality_ok=True,
                                    acceptance_drop_pp=0,consumption_pct=-20),**kw))['action']

    def test_incidents(self):
        self.assertEqual(self.action(critical=True,pairs=0),'revertir')
        self.assertEqual(self.action(serious=2),'revertir')
        self.assertEqual(self.action(security=True),'suspender')
        self.assertEqual(self.action(infrastructure=True,acceptance_drop_pp=20),'investigar')

    def test_thresholds(self):
        self.assertEqual(self.action(pairs=9,acceptance_drop_pp=11),'congelar')
        self.assertEqual(self.action(contradictory=True),'congelar')
        self.assertEqual(self.action(acceptance_drop_pp=11),'revertir')
        self.assertEqual(self.action(acceptance_drop_pp=10,consumption_pct=20,sustained=True),'evaluar')
        self.assertEqual(self.action(consumption_pct=21,sustained=True),'suspender')
        self.assertEqual(self.action(consumption_pct=21),'evaluar')
        self.assertEqual(self.action(consumption_pct=None),'congelar')
        self.assertEqual(self.action(quality_ok=False),'congelar')
        self.assertEqual(self.action(),'proponer')
        self.assertEqual(self.action(risk='alto',pairs=20,consumption_pct=-30),'congelar')
        self.assertEqual(self.action(risk='crítico',pairs=30,independent_review=True),'evaluar')
        with self.assertRaises(ValueError):
            self.action(critical='false')
