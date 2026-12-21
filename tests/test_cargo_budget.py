import tempfile
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from audit import cargo_budget as cargo
from integrations.lexvox import cargo_jobs


class Budget(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name).resolve()
        with patch.object(cargo,'folder',return_value=self.root):
            self.db=cargo.connect()
        self.addCleanup(self.db.close)
        self.ps=Mock(NoSuchProcess=ProcessLookupError,AccessDenied=PermissionError)
        self.ps.cpu_count.return_value=16
        self.ps.virtual_memory.return_value=Mock(total=48<<30,available=32<<30)
        self.ps.Process.side_effect=lambda pid: Mock(pid=pid,create_time=lambda:float(pid))
        self.state=dict(mode='interactive',rust_count=0)

    def start(self,pid,limit=4):
        return cargo.reserve(self.db,self.ps,self.ps.Process(pid),self.state,'sample',limit)

    def test_simultaneous_starts_and_recovery(self):
        self.assertEqual(self.start(1),4)
        self.assertEqual(self.start(2),4)
        self.assertEqual(self.start(3),0)
        self.ps.Process.side_effect=lambda pid: Mock(pid=pid,create_time=lambda:99.0 if pid==1 else float(pid))
        self.assertEqual(self.start(3),4)
        self.assertEqual(cargo.active(self.db,self.ps),8)

    def test_unrelated_compilers_and_new_reservations(self):
        self.state['rust_count']=4
        self.assertEqual(self.start(1),4)
        self.assertEqual(self.start(2),0)

    def test_available_ram_cores_and_activity(self):
        self.ps.virtual_memory.return_value.available=11<<30
        self.assertEqual(self.start(1),1)
        self.assertEqual(self.start(2),0)
        self.ps.virtual_memory.return_value.available=32<<30
        self.state['rust_count']=8
        self.assertEqual(self.start(3),0)
        self.state['rust_count']=0
        self.assertEqual(self.start(4,2),2)

    def test_modes_hold_and_guard(self):
        self.state['holds']=['sample']
        self.assertEqual(self.start(1),0)
        self.state.update(holds=[],memory_guard='RAM')
        self.assertEqual(self.start(1),0)
        for mode in ('observe','max'):
            self.state['mode']=mode
            self.assertIsNone(self.start(1))

    def test_existing_limits(self):
        config=self.root/'.cargo'
        config.mkdir()
        (config/'config.toml').write_text('[build]\njobs=2')
        self.assertEqual(cargo.cargo_ceiling(self.root,{},16),2)
        self.assertEqual(cargo.cargo_ceiling(self.root,{'CARGO_BUILD_JOBS':'1'},16),1)
        self.assertEqual(cargo.cargo_ceiling(self.root,{'CARGO_BUILD_JOBS':'-2'},16),14)

    def test_guard_adapter_roundtrip(self):
        path=self.root/'.local/arnes/guardia-cargo.ps1'
        path.parent.mkdir(parents=True)
        original=cargo_jobs.KEY+b'\r\n'
        path.write_bytes(original)
        with patch.object(cargo_jobs.subprocess,'run'):
            cargo_jobs.install(self.root)
            cargo_jobs.install(self.root)
            self.assertEqual(path.read_bytes().count(b'--lexvox-guard'),1)
            cargo_jobs.install(self.root,True)
            self.assertEqual(path.read_bytes(),original)
            path.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                cargo_jobs.install(self.root)
