import unittest
from pathlib import Path
from unittest.mock import Mock
from audit.live_processes import LiveProcesses


class Processes(unittest.TestCase):
    def setUp(self):
        ps = Mock(Error=ProcessLookupError)
        ps.cpu_count.return_value = 4
        self.live = LiveProcesses(ps,'owner')
        self.db = Mock()
        self.db.execute.return_value = [(str(Path.cwd()),'outer'),(str(Path.cwd()/'audit'),'inner')]
        self.gov = Mock(status={},changed={})
        self.p = Mock(pid=45)
        self.p.username.return_value = 'owner'
        self.p.cwd.return_value = str(Path.cwd()/'audit')
        self.p.memory_info.return_value.rss = 2**20
        self.p.cpu_percent.return_value = 120
        self.p.nice.return_value = 32

    def read(self,name='node'):
        return self.live.read(self.db,[(self.p,name)],self.gov)

    def test_observe_only(self):
        self.assertIsNone(self.read()[0]['cpu'])
        row=self.read()[0]
        self.assertEqual((row['project'],row['cpu'],row['mb']),('inner',30,1))
        self.assertEqual(row['reason'],'Solo lectura')
        self.assertTrue(all(not call.args for call in self.p.nice.call_args_list))
        self.assertNotIn('cwd',row)
        self.p.cwd.return_value=str(Path.cwd())
        self.assertIsNone(self.read()[0]['cpu'])

    def test_owned_and_reused_pid(self):
        self.gov.changed={45:(self.p,64)}
        self.gov.status={'rows':[['inner','cargo',45,'Normal → baja']]}
        self.p.nice.return_value=64
        row=self.read('cargo')[0]
        self.assertEqual((row['initial'],row['current']),('Normal','Baja'))
        self.p=Mock(pid=45)
        self.p.username.return_value='owner'
        self.p.cwd.return_value=str(Path.cwd())
        self.p.nice.return_value=64
        self.p.memory_info.return_value.rss=0
        row=self.read()[0]
        self.assertIsNone(row['cpu'])
        self.assertEqual(row['initial'],'Baja')

    def test_out_of_scope(self):
        self.p.username.return_value='other'
        self.assertEqual(self.read(),[])
        self.p.username.return_value='owner'
        self.p.cwd.return_value=str(Path.cwd().parent)
        self.assertEqual(self.read(),[])
        self.p.cwd.side_effect=PermissionError
        self.assertEqual(self.read(),[])
