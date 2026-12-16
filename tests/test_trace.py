import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from audit.trace import analyze, intervals

BASE = "a"*40
ATTEMPT = dict(kind="attempt",id="try1",project="lexvox",spec="001-demo",
               task="T001",number=1,base=BASE,start=1000,required=["unit","integration"])
LINK = dict(kind="link",id="session:agent",attempt="try1")
UNIT = dict(kind="check",id="check1",attempt="try1",name="unit",start=5100,end=7100,result="pass")
INTEGRATION = dict(UNIT,id="check2",name="integration",start=6100,end=8100)
DECISION = dict(kind="decision",id="try1",end=10000,result="aceptado")
EVENTS = [ATTEMPT, LINK, UNIT, INTEGRATION, DECISION]
RUN = dict(kind="run",id="session:agent",project="lexvox",role="implementador",model="claude-demo",effort="medium",provider="anthropic",outcome="aceptado",start=2000,end=5000)
REQUEST = dict(kind="request",id="m",run="session:agent",input_new=10,cache_read=90,
               cache_write_5m=15,cache_write_1h=0,output_billed=5,confidence="measured")
QUALITY = dict(kind="quality",id="v",run="session:agent",result="aceptado")
SOURCE = [RUN, REQUEST, QUALITY]


class TraceTests(unittest.TestCase):
    def test_duplicates_and_overlap(self):
        rows = list(reversed((EVENTS+SOURCE)*2))
        r = analyze(rows)
        self.assertEqual(r["requests"],1)
        a = r["attempts"][0]
        self.assertTrue(a["complete"])
        self.assertEqual(a["tokens"]["output_billed"],5)
        self.assertEqual(a["wall_ms"],9000)
        self.assertEqual(a["controls"],dict(union_ms=3000,sum_ms=4000,simultaneous_ms=1000,peak=2))
        self.assertEqual(intervals([(0,2),(2,5)])["peak"],1)

    def test_conflicts(self):
        for event in [dict(REQUEST,input_new=22),dict(UNIT,id="x",end=12000),
                      dict(LINK,id="unregistered"),dict(REQUEST,id="orphan",run="missing"),
                      dict(REQUEST,id="bad",input_new=-1),dict(REQUEST,id="bad",prompt="private"),
                      dict(ATTEMPT,id="duplicate"),dict(UNIT,id="bad",end=1)]:
            with self.subTest(event=event["id"]),self.assertRaises(ValueError):
                analyze(EVENTS+SOURCE+[event])
        with self.assertRaises(ValueError):
            analyze(SOURCE,Path("not-read"))
        with self.assertRaises(ValueError):
            analyze(EVENTS+[dict(RUN,task="T002")])

    def test_unlinked(self):
        r = analyze(SOURCE)
        self.assertEqual(r["unlinked_runs"],1)
        self.assertFalse(r["attempts"])
        self.assertEqual(r["unlinked_usage"]["tokens"]["cache_read"],90)

    def test_quality_gate(self):
        for rows in [EVENTS[:-1]+SOURCE,EVENTS+[dict(RUN,outcome=None), REQUEST],EVENTS+[RUN,QUALITY],
                     [ATTEMPT,LINK,UNIT,DECISION]+SOURCE,
                     EVENTS+SOURCE+[dict(QUALITY,id="q2",result="devuelto")],
                     EVENTS+SOURCE+[dict(UNIT,id="late",end=8900,result="fail")]]:
            self.assertFalse(analyze(rows)["attempts"][0]["complete"])
        result = analyze(EVENTS+[RUN,QUALITY,dict(REQUEST,cache_read=None)])
        self.assertIsNone(result["attempts"][0]["tokens"]["cache_read"])
        self.assertFalse(result["attempts"][0]["complete"])

    def test_parent(self):
        with self.assertRaises(ValueError):
            analyze(EVENTS+[dict(RUN,parent=RUN["id"])])
        parent = dict(RUN,id="shared",role="coordinador")
        r = analyze(EVENTS+[parent,dict(RUN,parent="shared"),REQUEST,QUALITY,
                            dict(REQUEST,id="coord",run="shared")])
        self.assertEqual(r["unlinked_usage"]["requests"],1)
        self.assertEqual(r["attempts"][0]["requests"],1)

    @unittest.skipUnless(os.environ.get("AF_HARNESS_TEST"), "Optional isolated compatibility test")
    def test_harness(self):
        src = Path(os.environ["AF_HARNESS_TEST"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"telemetria/migraciones").mkdir(parents=True)
            for name in ("registrar-modelos.mjs","registrar-resultado.mjs","telemetria/esquema.mjs",
                         "telemetria/proyecto.mjs","telemetria/tarea.mjs","telemetria/migraciones/001-inicial.sql"):
                shutil.copyfile(src/name,root/name)
            shutil.copyfile(Path(__file__).parent/"fixtures/trace-pilot.mjs",root/"pilot.mjs")
            subprocess.run(["node","pilot.mjs"],cwd=root,check=True,timeout=20)
            db = root/"synthetic.sqlite"
            before = hashlib.sha256(db.read_bytes()).digest()
            result = analyze(EVENTS,db)
            self.assertEqual(result,analyze(EVENTS,db))
            self.assertEqual(result,analyze(EVENTS+SOURCE))
            self.assertEqual(hashlib.sha256(db.read_bytes()).digest(),before)
            self.assertEqual(analyze([],db)["unlinked_runs"],1)

    def test_journal(self):
        from audit.record import emit, read, control
        from audit.trace import load
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"trace.sqlite"
            for event in EVENTS+SOURCE:
                emit(path,event)
                emit(path,event)
            self.assertEqual(analyze(load(path)),analyze(EVENTS+SOURCE))
            with self.assertRaises(ValueError):
                emit(path,dict(UNIT,result="fail"))
            with control(path,"try1","unknown"):
                pass
            self.assertEqual(read(path)[-1]["result"],"unknown")
            with self.assertRaises(RuntimeError):
                with control(path,"try1","failed"):
                    raise RuntimeError("private message")
            self.assertEqual(read(path)[-1]["result"],"fail")
            self.assertNotIn("private message",str(read(path)))
