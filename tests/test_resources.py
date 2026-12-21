import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from audit import resources as r


class Resources(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        mock = patch.object(r, 'folder', return_value=self.root)
        mock.start()
        self.addCleanup(mock.stop)
        self.db = r.connect()
        self.addCleanup(self.db.close)
        self.line = "2026-12-17T10:00:10,b,001-demo,verificacion,cargo test private,8,20,6,14,0,100"

    def test_overlap(self):
        self.assertEqual(r.union([(10,15),(12,17),(12,14),(20,21)]),8)

    def test_history(self):
        r.register(self.db,self.root)
        file=self.root/'.local/arnes/ejecuciones-v2.csv'
        file.parent.mkdir(parents=True)
        file.write_text('inicio,slot,rama,fase,orden,espera_s,duracion_s,compilacion_s,resto_s,bloqueos,codigo\n'+self.line+'\ninvalid\nunfinished')
        label=self.root.name
        self.assertEqual(r.ingest(self.db,self.root,label),dict(status='ok',imported=1,rejected=1))
        self.assertEqual(r.ingest(self.db,self.root,label)['imported'],0)
        record=dict(self.db.execute("SELECT * FROM runs").fetchone())
        self.assertNotIn('private',str(record))
        self.assertNotIn('001-demo',str(record))
        self.assertEqual(record['spec'],'001')
        at=record['at']
        out=r.report(self.db,at,at+1)['projects'][label]
        self.assertEqual(out['failed'],1)
        self.assertNotIn('high',out)
        self.assertFalse(r.report(self.db,at-1,at)['projects'][label].get('runs'))

    def test_cpu_coverage(self):
        self.db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',r.parse(self.line,'a'))
        row=dict(self.db.execute('SELECT * FROM runs').fetchone())
        samples=[dict(at=row['at']+i,interval=2,cpu=95) for i in range(2,21,2)]
        stats=r.classify([row,dict(row,at=row['at']+60,code=0),dict(row,phase='rojo')],samples)
        self.assertEqual((stats['verificacion'],stats['high_fail'],stats['later_ok']),(2,1,1))
        self.assertNotIn('high',r.classify([row],samples[:4]))
        self.assertNotIn('high',r.classify([row],[]))

    def test_invalid(self):
        with self.assertRaises(ValueError):
            r.parse(self.line.replace(',8,',',-1,'),'a')
        with self.assertRaises(ValueError):
            r.parse(self.line.replace('verificacion','invalid'),'a')
    def test_documentalia_gates(self):
        import json
        file=r.source_path(self.root,'Documentalia')
        file.parent.mkdir(parents=True)
        base=dict(id='one',date='2026-12-20T15:40:00Z',command='node scripts/benchmark.mjs',
                  task='private',result='FALLA',seconds=3.7,waitSeconds=5)
        entries=[dict(base,result='EN_CURSO'),base,dict(base,id='two',result='PASA'),
                 dict(base,id='three',command='other'),dict(base,id='four',seconds=-1)]
        file.write_text(''.join(json.dumps(e)+'\n' for e in entries)+'{"partial":')
        self.assertEqual(r.ingest(self.db,self.root,'Documentalia'),dict(status='ok',imported=2,rejected=1))
        self.assertEqual(r.ingest(self.db,self.root,'Documentalia')['imported'],0)
        rows=[dict(row) for row in self.db.execute('select * from runs')]
        self.assertEqual([x['code'] for x in rows],[1,0])
        self.assertNotIn('private',str(rows))
        self.assertEqual((rows[0]['wait'],rows[0]['duration']),(5,4))
