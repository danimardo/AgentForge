import sqlite3
import unittest
from unittest.mock import patch
from plugin import monitor as m


class Monitor(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("CREATE TABLE state(k TEXT PRIMARY KEY,v TEXT)")

    def tearDown(self):
        self.db.close()

    def test_memory(self):
        import json
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp, patch.object(m, "folder", return_value=Path(tmp)):
            self.assertIsNone(m.memory("demo"))
            db = sqlite3.connect(Path(tmp)/"knowledge.sqlite")
            db.execute("CREATE TABLE cards(id TEXT,data TEXT)")
            for name in ("demo", "demo2"):
                db.execute("INSERT INTO cards VALUES(?,?)", (name,json.dumps(dict(
                    project=name,id=name,state="experimental",body="private",version_id=1))))
            db.commit()
            db.close()
            self.assertEqual(m.memory("demo"), [dict(id="demo",state="experimental",version=1,evidence=0)])

    def test_windows(self):
        self.assertIsNone(m.window({"percent": 0})["p"])
        self.assertIsNone(m.instant("0001-01-01T00:00:00Z"))
        self.assertEqual(m.window({"known": True, "percent": 0})["p"], 0)

    @patch.object(m, "query")
    def test_share(self, query):
        query.return_value = [{"name": "a", "status": "ok", "secret": "excluded"}]
        first = m.quotas(self.db, "poll")
        self.assertNotIn("secret", str(first))
        self.assertEqual(first, m.quotas(self.db, "poll"))
        query.assert_called_once_with("poll")
        query.side_effect = OSError()
        self.assertEqual(m.quotas(self.db, "retry")["accounts"], first["accounts"])

    def test_retention(self):
        item = {"at": 500, "status": "ok", "name": "a"}
        m.history(self.db, [item, item], 500)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM history").fetchone()[0], 1)
        m.history(self.db, [], 500+86400*31)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM history").fetchone()[0], 0)

    def test_trend(self):
        def row(at, value, reset):
            return dict(name='a', at=at, five=dict(p=value, reset=reset))
        rows = [row(100, 5, 4000), row(3700, 25, 4000)]
        self.assertEqual(m.trends(rows)[0]['rate'], 20)
        result = m.trends(rows+[row(4500, 0, 8000)])[0]
        self.assertIsNone(result['rate'])
        self.assertEqual(result['resets'], 1)
        self.assertEqual(m.trends(rows, "week")[0]["reason"], "Sin lectura")
        self.assertEqual(m.trends([dict(r, week=r['five']) for r in rows], "week")[0]["series"], [5,25])

    def test_metadata(self):
        row = dict(id='abc', session='private', finish=m.time.time()*1000, input=4, command='secret')
        m.save_events(self.db, [row, row])
        events = self.db.execute('SELECT data FROM events').fetchall()
        self.assertEqual(len(events), 1)
        self.assertNotIn('private', events[0][0])
        self.assertNotIn('secret', events[0][0])
        m.history(self.db, [], int(m.time.time())+86400*31)
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM events").fetchone()[0], 0)
        data = m.json.loads(self.db.execute("SELECT data FROM daily").fetchone()[0])
        self.assertEqual(data["events"], 1)
        self.assertEqual(data["input"], 4)

    def test_evidence(self):
        item = dict(kind='check', state='OK', project='p', spec='s', technology='t',
                    check='build', start=0, finish=20000, session='a')
        self.assertEqual(m.advise([item], m.LIMITS), [])
        self.assertEqual(m.advise([item]*4, m.LIMITS)[0]['area'], 'Pruebas')

    def test_quality_gate(self):
        from audit.lab import result
        spec = dict(seconds=5, tokens=100)
        self.assertTrue(result(spec, 5, 100, 1, 0, 'pass')['comparable'])
        self.assertFalse(result(spec, 6, 100, 1, 0, 'pass')['comparable'])
        self.assertFalse(result(spec, 4, 101, 1, 0, 'pass')['comparable'])
        self.assertFalse(result(spec, 4, 90, 1, 0, 'unknown')['comparable'])

    def test_prompt_round_trip(self):
        import contextlib
        import io
        import tempfile
        from pathlib import Path
        from audit import proposals as p
        with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
            root = Path(tmp)
            report = root/"data.json"
            p.write(report, dict(advice=[dict(technology="Tauri", area="Pruebas")]))
            prompt = root/"demo.md"
            original = b"# Example\r\n"
            prompt.write_bytes(original)
            with patch.object(p, "ROOTS", {"Tauri":root}):
                proposal = p.propose(report, 1, prompt, root)
                self.assertEqual(prompt.read_bytes(), original)
                with patch("builtins.input", return_value="NO"), self.assertRaises(SystemExit):
                    p.review(proposal, "apply")
                with patch("builtins.input", return_value="AUTORIZO"):
                    p.review(proposal, "apply")
                    updated = prompt.read_bytes()
                    self.assertNotEqual(updated, original)
                    prompt.write_bytes(b"edited")
                    with self.assertRaises(ValueError):
                        p.review(proposal, "revert")
                    prompt.write_bytes(updated)
                    p.review(proposal, "revert")
                    self.assertEqual(prompt.read_bytes(), original)

    def test_worktree(self):
        import tempfile
        from pathlib import Path
        from audit.lab import git
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            git(root, "init", "--quiet")
            git(root, "-c", "user.name=Demo", "-c", "user.email=demo@example.org",
                "commit", "--no-gpg-sign", "--allow-empty", "-m", "fixture")
            head = git(root, "rev-parse", "HEAD")
            work = root/"work"
            git(root, "worktree", "add", "--quiet", "--detach", str(work), head)
            self.assertEqual(git(work, "rev-parse", "HEAD"), head)
            git(root, "worktree", "remove", str(work))

    def test_overlapping_readers(self):
        import tempfile
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        with tempfile.TemporaryDirectory() as tmp, patch.dict(m.os.environ, LOCALAPPDATA=tmp):
            entered, release = Event(), Event()

            def read(mode):
                db = m.connect()
                try:
                    return m.quotas(db, mode)
                finally:
                    db.close()

            def query(mode):
                entered.set()
                release.wait(5)
                return [{"name":"a", "status":"ok"}]

            with patch.object(m, "query", side_effect=query) as cmd, ThreadPoolExecutor(2) as pool:
                future = pool.submit(read, "poll")
                self.assertTrue(entered.wait(5))
                self.assertTrue(read("poll")["busy"])
                release.set()
                self.assertFalse(future.result()["error"])
                cmd.assert_called_once()
