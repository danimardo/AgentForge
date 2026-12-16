"""Integration test in a preconfigured, detached worktree only."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import unittest

from audit.trace import analyze, load


@unittest.skipUnless(os.environ.get("AF_PILOT_WORKTREE"), "Optional isolated LexVox pilot")
class Pilot(unittest.TestCase):
    def test_isolated_bridge(self):
        worktree = Path(os.environ["AF_PILOT_WORKTREE"]).resolve(strict=True)
        home = Path(__file__).resolve().parents[1]
        installed = worktree/"scripts/arnes/agentforge-bridge.mjs"
        self.assertEqual(installed.read_bytes(),(home/"integrations/lexvox/bridge.mjs").read_bytes())
        proc = subprocess.run(["node",str(home/"integrations/lexvox/pilot.mjs")],
                              cwd=worktree,check=True,capture_output=True,timeout=60)
        info = json.loads(proc.stdout)
        for key,source,complete in (("journal","db",False),("fullJournal","fullDb",True)):
            db = Path(info[source])
            journal = Path(info[key])
            before = hashlib.sha256(db.read_bytes()).digest()
            result = analyze(load(journal),db)
            self.assertEqual(result["requests"],3)
            self.assertEqual(result["unlinked_runs"],0)
            a, = result["attempts"]
            self.assertEqual(a["complete"],complete)
            self.assertEqual(a["tokens"]["cache_write_1h"],200 if complete else None)
            self.assertEqual(a["tokens"]["output_billed"],78)
            self.assertEqual(a["decision"],"aceptado")
            self.assertEqual(analyze([],db)["unlinked_runs"],1)
            self.assertEqual(before,hashlib.sha256(db.read_bytes()).digest())
