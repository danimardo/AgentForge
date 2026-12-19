import unittest
from pathlib import Path
from unittest.mock import patch
from audit.windows_features import Alerts, _command


class AlertTests(unittest.TestCase):
    def test_startup_command_uses_isolated_pythonw_and_absolute_entrypoint(self):
        with patch('audit.windows_features.Path.is_file', return_value=True):
            command = _command()
        self.assertIn('pythonw.exe', command.lower())
        self.assertIn(' -I ', command)
        self.assertIn(str(Path(__file__).resolve().parent.parent / 'agentforge.py'), command)
        self.assertTrue(command.endswith('resources serve'))

    def test_sustained_deduplicated_and_rearmed(self):
        alerts = Alerts()
        with patch('audit.windows_features.time.monotonic', side_effect=[0, 61, 62, 63, 64, 125]), patch('audit.windows_features._notify') as notify:
            alerts.check(95, 96, {'project': 3}, False)
            self.assertEqual(notify.call_count, 2)
            alerts.check(95, 96, {'project': 3}, False)
            self.assertEqual(notify.call_count, 4)
            alerts.check(95, 96, {'project': 3}, False)
            self.assertEqual(notify.call_count, 4)
            alerts.check(0, 0, {}, True)
            alerts.check(95, 0, {'project': 3}, True)
            alerts.check(95, 0, {'project': 3}, True)
            self.assertEqual(notify.call_count, 6)


if __name__ == '__main__':
    unittest.main()
