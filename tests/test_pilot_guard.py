import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


@unittest.skipUnless(shutil.which('pwsh') and shutil.which('git'), 'Requires PowerShell and Git')
class PilotGuard(unittest.TestCase):
    def test_roundtrip(self):
        tool = Path(__file__).resolve().parents[1] / 'integrations/playwright/pilot.ps1'
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            subprocess.run(['git', 'init', '-q'], cwd=root, check=True)
            (root / '.gitignore').write_text('.local/\n')
            guard = root / '.local/arnes/guardia-e2e.ps1'
            guard.parent.mkdir(parents=True)
            original = b"# guard\r\n& (Join-Path $PSScriptRoot 'guardia-cargo.ps1') -Playwright -Fase verificacion -PwArgs $args\r\nexit $LASTEXITCODE\r\n"
            guard.write_bytes(original)

            def run(action, check=True):
                return subprocess.run(['pwsh', '-NoProfile', '-File', str(tool), action],
                                      cwd=root, check=check, capture_output=True)

            run('enable')
            run('enable')
            self.assertEqual(guard.read_bytes().count(b'AgentForge Playwright BEGIN'), 1)
            run('disable')
            self.assertEqual(guard.read_bytes(), original)
            guard.write_bytes(b'custom')
            self.assertNotEqual(run('enable', False).returncode, 0)
            self.assertEqual(guard.read_bytes(), b'custom')
