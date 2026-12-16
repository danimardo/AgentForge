from pathlib import Path
import json
import os
import sqlite3
import subprocess
import unittest
import uuid

from audit.observe import marks, report


class ObserverTests(unittest.TestCase):
    def test_only_marks(self):
        self.assertEqual(marks("- [x] T101 example\n- [ ] T100\n T002 not a checkbox"),
                         {"T101":True,"T100":False})

    @unittest.skipUnless(os.environ.get("AF_OBSERVE_TEST"),"Detached test harness only")
    def test_real_hook(self):
        root=Path(os.environ["AF_OBSERVE_TEST"]).resolve(strict=True)
        self.assertTrue((root/".git").is_file())
        self.assertEqual(subprocess.check_output(["git","rev-parse","--abbrev-ref","HEAD"],cwd=root).strip(),b"HEAD")
        src=root/"scripts/arnes"
        self.assertEqual((src/"agentforge-observe.mjs").read_bytes(),
                         (Path(__file__).resolve().parents[1]/"integrations/lexvox/observe.mjs").read_bytes())
        db=root/".local/agentforge/observation.sqlite"
        fixture=src/"telemetria/fixtures/om-03/agent-fx0001.jsonl"
        sid=uuid.uuid4().hex
        def emit(desc):
            data=dict(description=desc,agent_type="implementador",agent_transcript_path=str(fixture),
                      agent_id="test",session_id=sid)
            proc=subprocess.run(["node","scripts/arnes/registrar-modelos.mjs"],cwd=root,
                input=json.dumps(data).encode(),capture_output=True,check=True,timeout=15,
                env={k:v for k,v in os.environ.items() if not k.startswith("RT_")})
            self.assertIn(b"systemMessage",proc.stdout)
        emit("[T123] private-content")
        old=report(root)
        emit("[T123] private-content")
        self.assertEqual(old,report(root))
        self.assertGreaterEqual(old["checks"]["same_counts"],1)
        self.assertGreaterEqual(old["checks"]["missing_usage"],1)
        self.assertEqual(old["native_tasks"][-1]["requests"],3)
        self.assertNotIn(b"private-content",db.read_bytes())
        self.assertNotIn(sid.encode(),db.read_bytes())
        log=sqlite3.connect(db)
        try:
            log.execute("BEGIN IMMEDIATE")
            emit("[T123] private-content")
        finally:
            log.close()
        emit("[T123] + T125")
        self.assertEqual(report(root)["observed"].get("ambiguous",0),old["observed"].get("ambiguous",0)+1)
