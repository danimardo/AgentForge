import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

from audit.governor import Governor, eligible


class Schedule(unittest.TestCase):
    def setUp(self):
        self.ps = Mock(NORMAL_PRIORITY_CLASS=32, BELOW_NORMAL_PRIORITY_CLASS=16384,
                       IDLE_PRIORITY_CLASS=64, Error=OSError, NoSuchProcess=ProcessLookupError)
        self.gov = Governor(self.ps)
        self.db = Mock()
        self.db.execute.return_value = [(str(Path.cwd()), 'demo')]
        self.proc = Mock(pid=42)
        self.proc.username.return_value = self.gov.user
        self.proc.cwd.return_value = str(Path.cwd())
        self.parent = Mock()
        self.parent.name.return_value = 'codex.exe'
        self.parent.username.return_value = self.gov.user
        self.proc.parents.return_value = [self.parent]
        self.proc.nice.return_value = 32

    def tick(self, t, mode='balanced', cpu=85, ram=40, disk=0, priorities=None):
        self.gov.tick(self.db,cpu,ram,disk,[(self.proc,'rustc')],mode,t,priorities)
        return self.gov.status

    def test_simulation(self):
        self.tick(0,'observe',cpu=96)
        self.assertTrue(self.tick(6,'observe',cpu=96)['hold'])
        self.assertFalse(self.gov.changed)
        self.assertTrue(all(not call.args for call in self.proc.nice.call_args_list))

    def test_delay_and_recovery(self):
        self.tick(0)
        self.assertFalse(self.tick(5)['pressure'])
        self.tick(6)
        self.proc.nice.assert_called_with(16384)
        self.proc.nice.return_value=16384
        self.assertTrue(self.tick(7,cpu=20)['pressure'])
        self.assertFalse(self.tick(22,cpu=20)['pressure'])
        self.proc.nice.assert_called_with(32)

    def test_external_change(self):
        self.tick(0)
        self.tick(7)
        self.proc.nice.return_value=64
        self.tick(8,'max')
        self.assertFalse(self.gov.changed)
        self.proc.nice.assert_called_with()

    def test_external_restore_to_normal_remains_in_control_under_pressure(self):
        self.tick(0)
        self.tick(6)
        self.proc.nice.reset_mock()
        self.tick(7)
        self.tick(8)
        self.assertFalse(self.gov.changed)
        self.assertTrue(all(not call.args for call in self.proc.nice.call_args_list))

    def test_restore_checks_that_the_original_process_still_exists(self):
        self.tick(0)
        self.tick(6)
        self.proc.nice.return_value = 16384
        self.proc.nice.reset_mock()
        self.proc.is_running.side_effect = [True, False]
        self.gov.restore()
        self.assertFalse(self.gov.changed)
        self.proc.nice.assert_called_once_with()

    def test_owner_cache_still_checks_liveness_and_directory(self):
        self.tick(0)
        self.tick(2)
        self.assertEqual(self.proc.parents.call_count,1)
        self.parent.is_running.return_value=False
        self.assertFalse(self.tick(4)['rows'])
        self.parent.is_running.return_value=True
        self.proc.cwd.return_value=str(Path.cwd().parent)
        self.assertFalse(self.tick(6)['rows'])

    def test_scope(self):
        roots=[(Path.cwd(),'demo')]
        self.assertIsNone(eligible(self.proc,roots,'other'))
        self.assertIsNone(eligible(self.proc,[],self.gov.user))
        self.parent.name.return_value='explorer.exe'
        self.assertIsNone(eligible(self.proc,roots,self.gov.user))
        self.parent.name.return_value='codex-x86_64-pc-windows-msvc.exe'
        self.assertEqual(eligible(self.proc,roots,self.gov.user),'demo')
        self.parent.is_running.return_value=False
        self.assertIsNone(eligible(self.proc,roots,self.gov.user))

    def test_memory_and_disk_only_gate(self):
        self.tick(0,cpu=10,ram=95)
        self.assertTrue(self.tick(7,cpu=10,ram=95)['hold'])
        self.assertFalse(self.tick(8,cpu=10,disk=400)['pressure'])
        self.assertFalse(self.tick(9,'max')['hold'])

    def test_interactive_priority_progression(self):
        priorities = {'demo': 'background', 'work': 'normal', 'active': 'preferred'}
        for start, cpu, levels, holds in (
            (0, 50, [1, 0, 0], []),
            (7, 65, [2, 1, 0], []),
            (14, 80, [2, 2, 1], ['demo']),
            (21, 90, [2, 2, 1], ['demo', 'work']),
            (28, 95, [2, 2, 2], ['active', 'demo', 'work']),
        ):
            with self.subTest(cpu=cpu):
                self.tick(start, 'interactive', cpu, priorities=priorities)
                result = self.tick(start+6, 'interactive', cpu, priorities=priorities)
                self.assertEqual([result['levels'][priority] for priority in priorities.values()], levels)
                self.assertEqual(result['holds'], holds)
                self.assertEqual(result['reasons'], ['CPU'] if holds else [])
                self.proc.nice.return_value = {1: 16384, 2: 64}[levels[0]]
        self.tick(35, 'interactive', 60, priorities=priorities)
        self.assertEqual(self.tick(50, 'interactive', 60, priorities=priorities)['holds'], [])

    def test_idle_process_recovers_through_below_normal(self):
        priorities = {'demo': 'background'}
        self.tick(0, 'interactive', 65, priorities=priorities)
        self.tick(6, 'interactive', 65, priorities=priorities)
        self.proc.nice.assert_called_with(64)
        self.proc.nice.return_value = 64
        self.tick(7, 'interactive', 55, priorities=priorities)
        self.tick(22, 'interactive', 55, priorities=priorities)
        self.proc.nice.assert_called_with(16384)
        self.proc.nice.return_value = 16384
        self.tick(23, 'observe', 95, priorities=priorities)
        self.proc.nice.assert_called_with(32)

    def test_ram_and_disk_gate_every_project_without_candidates(self):
        priorities = {'work': 'normal', 'demo': 'background', 'active': 'preferred'}
        for ram, disk, reason in ((95, 0, 'RAM'), (40, 250, 'disco')):
            with self.subTest(reason=reason):
                self.gov.tick(self.db, 10, ram, disk, [], 'max', 0, priorities)
                self.gov.tick(self.db, 10, ram, disk, [], 'interactive', 1, priorities)
                self.gov.tick(self.db, 10, ram, disk, [], 'interactive', 7, priorities)
                self.assertEqual(self.gov.status['holds'], ['active', 'demo', 'work'])
                self.assertEqual(self.gov.status['reasons'], [reason])

    @unittest.skipUnless(os.name=='nt','Windows')
    def test_windows_restore(self):
        try:
            import psutil
        except ImportError:
            self.skipTest('psutil')
        with subprocess.Popen([sys.executable,'-c','import time; time.sleep(20)'],
                              creationflags=subprocess.NORMAL_PRIORITY_CLASS) as child:
            try:
                self.proc=psutil.Process(child.pid)
                self.gov=Governor(psutil)
                with patch('audit.governor.eligible',return_value='demo'):
                    self.tick(0)
                    self.tick(7)
                    self.assertEqual(self.proc.nice(),psutil.BELOW_NORMAL_PRIORITY_CLASS)
                    self.gov.restore()
                    self.assertEqual(self.proc.nice(),psutil.NORMAL_PRIORITY_CLASS)
            finally:
                child.terminate()
