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
