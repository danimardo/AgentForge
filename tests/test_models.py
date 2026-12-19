import unittest
from audit import models,trace
from audit.trace_demo import example


def sample(project,task,variant):
    events=example()
    events[0].update(technology='Tauri',work='interfaz',difficulty='media',risk='medio')
    events[-1].update(rework=1 if variant else 2)
    item=trace.analyze(events)['attempts'][0]
    item.update(project=project,task=task)
    item['executions'][0].update(model='B' if variant else 'A',ref=project+task+str(variant))
    if variant:
        item['wall_ms']+=20
        item['tokens']['input_new']-=1
    return item


class ModelTests(unittest.TestCase):
    def setUp(self):
        self.items=[sample(project,task,v) for project,task in [('x','T1'),('x','T2'),('y','T1')]
                    for v in [0,1]]

    def test_matched(self):
        row=models.assess(self.items*2,'x')['rows'][0]
        self.assertEqual((row['local'],row['projects'],row['n']),(2,2,3))
        self.assertEqual(row['goals']['calidad'],'Ensayar B')
        self.assertEqual(row['goals']['ahorro'],'Ensayar B')
        self.assertIn('Mantener',row['goals']['velocidad'])
        self.assertFalse(models.assess(self.items,'other')['rows'])
        self.assertEqual(models.assess(self.items,'y')['rows'][0]['confidence'],'insuficiente')

    def test_rejected_and_unknown(self):
        x,y=self.items[:2]
        for patch in (dict(complete=False),dict(risk='alto'),dict(rework=None),dict(required=['extra']),
                      dict(technology='Other'),dict(base='b'*40),dict(work=None)):
            self.assertFalse(models.assess([x,dict(y,**patch)],'x')['rows'])
        rejected=dict(x,work=None,decision='rechazado')
        self.assertFalse(models.assess([x,y,rejected],'x')['rows'])

    def test_risk(self):
        rows=models.assess([dict(a,risk='alto') for a in self.items],'x')['rows']
        self.assertTrue(all(v.startswith('Mantener') for v in rows[0]['goals'].values()))
        self.assertEqual(models.suggest('Documentar permisos de acceso')['risk'],'alto')
        self.assertEqual(models.suggest('Actualizar README')['work'],'documentacion')
        with self.assertRaises(ValueError):
            trace.validate(dict(example()[0],risk='inventado'))

    def test_script(self):
        a=dict(family='check',code=0,fingerprint='private')
        self.assertFalse(models.scripts([a,a,dict(a,code=1)]))
        self.assertEqual(models.scripts([a]*3),[['check',1,3]])
