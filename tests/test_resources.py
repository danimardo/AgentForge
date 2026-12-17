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
