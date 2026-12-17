import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from audit import releases


class Releases(unittest.TestCase):
    def test_marker(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(releases,'folder',return_value=Path(tmp)), patch.object(releases,'release') as fetch:
            fetch.return_value=dict(tag='v1')
            def status(ack=False):
                return next(releases.inventory(['spec-kit'],ack))['state']
            self.assertEqual(status(),'primera consulta')
            self.assertEqual(status(True),'primera consulta')
            self.assertEqual(status(),'sin cambio')
            fetch.return_value=dict(tag='v2')
            self.assertEqual(status(),'revisar')
            fetch.side_effect=OSError()
            self.assertEqual(status(True),'sin datos')
            self.assertEqual((Path(tmp)/'seen-spec-kit.txt').read_text(),'v1')
