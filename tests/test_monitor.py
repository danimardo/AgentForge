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

    def test_trend(self):
        def row(at, value, reset):
            return dict(name='a', at=at, five=dict(p=value, reset=reset))
        rows = [row(100, 5, 4000), row(3700, 25, 4000)]
        self.assertEqual(m.trends(rows)[0]['rate'], 20)
        result = m.trends(rows+[row(4500, 0, 8000)])[0]
        self.assertIsNone(result['rate'])
        self.assertEqual(result['resets'], 1)

    def test_metadata(self):
        row = dict(id='abc', session='private', finish=m.time.time()*1000, input=4, command='secret')
        m.save_events(self.db, [row, row])
        events = self.db.execute('SELECT data FROM events').fetchall()
        self.assertEqual(len(events), 1)
        self.assertNotIn('private', events[0][0])
        self.assertNotIn('secret', events[0][0])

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
