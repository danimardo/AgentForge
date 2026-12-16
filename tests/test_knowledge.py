import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from audit import knowledge as k


class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for obj in (patch.object(k, "folder", return_value=self.root),
                    patch.object(k, "ROOT", self.root)):
            obj.start()
            self.addCleanup(obj.stop)
        self.db = k.database()
        self.addCleanup(self.db.close)
        self.card = dict(id="AF-A", state="aprobado", tags=["test"],
                         body="Práctica local", version_id=1, evidence=["test"])

    def add(self, private=False, **kwargs):
        card = dict(self.card, **kwargs)
        base = self.root/("private" if private else "knowledge")
        base.mkdir(exist_ok=True)
        path = base/(card["id"]+".md")
        path.write_text(k.markdown(card), encoding="utf8")
        return path

    def test_isolation_and_scope(self):
        self.add(True, project="demo", provider="codex")
        k.index(self.db)
        self.assertFalse(k.select(self.db, {}))
        self.assertFalse(k.select(self.db, {"project":"demo", "provider":"claude"}))
        args = {"project":"demo","provider":"codex"}
        self.assertIn("AF-A", k.select(self.db, args, "test"))
        self.assertFalse(k.select(self.db, args, skip=["AF-A"]))
        self.assertFalse(k.select(self.db, args, budget=10))

    def test_private_requires_scope(self):
        self.add(True)
        with self.assertRaises(ValueError):
            k.index(self.db)

    def test_lifecycle_and_revision(self):
        path = self.add(state="observación")
        k.index(self.db)
        self.assertFalse(k.select(self.db, {}))
        self.assertIn("AF-A", k.select(self.db, {}, research=True))
        with self.assertRaises(ValueError):
            k.transition(self.db, path, "aprobado", "demo")
        self.add(body="edit")
        with self.assertRaises(ValueError):
            k.index(self.db)

    def test_conflict(self):
        self.add(conflicts=["AF-B"])
        self.add(id="AF-B",body="Otra regla")
        k.index(self.db)
        answer = k.select(self.db, {})
        self.assertIn("Revisión", answer)
        self.assertNotIn("Otra regla", answer)

    def test_archive(self):
        for _ in range(2):
            k.archive(self.db, "test", {"request": 1})
        k.archive(self.db, "panel", {"request": 1})
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM cuts").fetchone()[0], 2)
        with self.assertRaises(ValueError):
            k.snapshot(dict(period=dict(n=2,unique_keys=1)),[])

    def test_import_only_hypotheses(self):
        item = dict(kind="check", project="demo", technology="Tauri", spec="test",
                    state="OK", session="one", check="build", start=0, finish=20000)
        report = self.root/"datos.json"
        report.write_text(k.encode({"events":[item]*4}),encoding="utf8")
        self.assertEqual(k.ingest(self.db, report),1)
        self.assertEqual(k.ingest(self.db, report),0)
        scope = {"project":"demo","tech":"Tauri"}
        self.assertFalse(k.select(self.db,scope))
        self.assertIn("hipótesis",k.select(self.db,scope,research=True))
