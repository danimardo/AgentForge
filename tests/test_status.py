import tempfile
import unittest
from pathlib import Path
from plugin.status import status, tasks


class StatusTests(unittest.TestCase):
    def test_examples_are_not_tasks(self):
        self.assertEqual(tasks("- [X] lista\n~~~md\n- [ ] ejemplo\n~~~\n* [ ] real"), (1, 2))

    def test_empty_stays_empty(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            self.assertIn("Sin carpeta specs", status(root)[-1])
            self.assertEqual(list(root.iterdir()), [])

    def test_missing_and_pending(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            spec = root/"specs/001"
            spec.mkdir(parents=True)
            self.assertIn("sin tasks.md", status(root)[-2])
            (spec/"tasks.md").write_text("- [ ] T001", encoding="utf-8")
            self.assertIn("1 pendiente", status(root)[-2])
