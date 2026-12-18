from pathlib import Path
import tempfile
import json
import os
import unittest
from unittest.mock import patch

from audit import resources as r, diagnostics as d, knowledge as k


class Diagnostics(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        m=patch.dict(os.environ,LOCALAPPDATA=str(self.root))
        m.start()
        self.addCleanup(m.stop)
        self.db=r.connect()
        self.addCleanup(self.db.close)
        self.db.execute('INSERT INTO projects VALUES(?,?)',(str(self.root),'demo'))
        row=r.parse('2026-12-17T17:00:00,a,007-test,verificacion,playwright test private,20,60,,,0,1','demo')
        self.db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',row)
        self.db.commit()
        self.start=row[2]

    def test_jitter(self):
        row=self.db.execute('SELECT * FROM runs').fetchone()
        points=[dict(at=self.start+i*10.01,cpu=53,interval=10.01) for i in range(1,6)]
        self.assertEqual(r.classify([row],points)['other_fail'],1)
        self.assertNotIn('other',r.classify([row],[dict(s,interval=15) for s in points]))
        self.assertNotIn('other',r.classify([row],[points[0]]*8))

    def test_sanitized(self):
        for theme in ['light','dark']:
            marker=self.root/'test-results'/theme/'error-context.md'
            marker.parent.mkdir(parents=True)
            marker.write_text('- Location: private.spec.ts:1\n# Error details\nError: expect(received)\nbutton-name\n# Snapshot\nsecret')
            os.utime(marker,(self.start+10,)*2)
        data=d.review(self.db,self.root,'demo',self.start,self.start+70)
        self.assertEqual(data['contexts'],{'accesibilidad: button-name':2})
        self.assertEqual(data['signatures'],1)
        self.assertNotIn('private',json.dumps(data))
        self.assertNotIn('secret',json.dumps(data))
        rows=list(self.db.execute('SELECT * FROM runs'))
        self.assertEqual(d.attach([(self.start,'example','id')],rows*2)['contexts'],{})

    def test_reschedule_and_project_isolation(self):
        now=self.start+70
        self.db.execute("INSERT INTO projects VALUES('another','other')")
        self.db.commit()
        first=d.run(self.db,now)
        self.assertEqual(first['other']['24h']['runs'],0)
        self.assertEqual(first['demo']['24h']['failed'],1)
        self.assertEqual(d.run(self.db,now+1),first)
        second=d.run(self.db,now+1800)
        self.assertEqual(second['demo']['30m']['runs'],0)
        self.assertEqual(first['demo']['2h'],second['demo']['2h'])
        d.run(self.db,now+1801,force=True)
        db=k.database()
        try:
            self.assertEqual(db.execute('SELECT count(*) FROM cuts').fetchone()[0],1)
            raw=db.execute('SELECT data FROM cards').fetchone()[0]
            self.assertEqual(json.loads(raw)['state'],'observación')
            self.assertEqual(json.loads(raw)['project'],'demo')
            self.assertEqual(len(list(self.root.rglob('AF-*-PW-*.md'))),1)
        finally:
            db.close()

    def test_attempts(self):
        from audit import attempts
        payload=dict(id='a'*36,revision='b'*40,total=1,clean=True,
            entries=[['f'*64,i,status,'passed',1000*self.start,400,category]
                     for i,status,category in [(0,'failed','assertion'),(1,'passed','none')]])
        info=dict(state='active',events=True,label='demo')
        with patch.object(attempts,'entry',return_value=info):
            attempts.ingest(self.db,payload)
            attempts.ingest(self.db,payload)
            with self.assertRaises(ValueError):
                attempts.ingest(self.db,dict(payload,revision='private'))
            with self.assertRaises(ValueError):
                info['events']=False
                attempts.ingest(self.db,payload)
        summary=attempts.summary(self.db,'demo',self.start,self.start+1)
        self.assertEqual(summary,dict(attempts=2,unexpected=1,assertion=1,recovered=1,clean_recovery=1))
        info['events']=True
        with patch.object(attempts,'entry',return_value=info):
            attempts.ingest(self.db,dict(payload,review=['f'*64]))
        stats=attempts.summary(self.db,'demo',self.start,self.start+1)
        self.assertEqual((stats['review_runs'],stats['review_attempts'],stats['review_ms']),(1,2,800))
        self.assertFalse(attempts.summary(self.db,'other',self.start,self.start+1))

    def test_missing_coverage(self):
        report=d.review(self.db,self.root,'demo',self.start,self.start+100)
        self.assertEqual(report['families']['playwright']['unknown'],1)
        self.assertEqual(report['families']['playwright'].get('high',0),0)
        self.assertFalse(report['contexts'])
