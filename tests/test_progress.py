import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from plugin import progress


class Progress(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp=Path(tmp.name).resolve()
        self.root=self.tmp/'proyecto'
        self.root.mkdir()
        env=patch.dict(os.environ,LOCALAPPDATA=str(self.tmp/'datos'))
        env.start()
        self.addCleanup(env.stop)

    def write(self,folder,spec,body):
        file=folder/'specs'/spec/'tasks.md'
        file.parent.mkdir(parents=True,exist_ok=True)
        file.write_text(body,encoding='utf8')

    def git(self,folder,*args):
        subprocess.run(['git','-c','user.name=t','-c','user.email=t@example.invalid','-c','commit.gpgsign=false',
                        '-c','core.hooksPath=','-C',str(folder),*args],check=True,capture_output=True)

    def repo(self,body):
        self.git(self.root,'init','-b','main')
        self.write(self.root,'001-demo',body)
        self.git(self.root,'add','.')
        self.git(self.root,'commit','-m','inicio')

    def tree(self,name):
        path=self.tmp/name
        self.git(self.root,'worktree','add','-b',name,str(path))
        return path

    def test_common_rules(self):
        r=progress.tasks('- [x] T01a uno\n* [ ] **T002** dos\n+ [X] sin id\n- [ ] sin id\n~~~\n- [x] T099\n~~~\n- [ ]no')
        self.assertEqual(r,{'T01A':True,'T002':False,'sin id#1':True,'sin id#2':False})
        self.assertEqual(progress.tasks('- [ ] T001\n- [x] t001'),{'T001':True})

    def test_script_is_irrelevant_and_empty_specs_are_ignored(self):
        self.write(self.root,'001-demo','- [x] T001')
        (self.root/'specs/002-nueva').mkdir()
        before=progress.read_specs(self.root,self.root)
        (self.root/'progreso.ps1').write_text('Get-TaskLines bestDone worktrees')
        self.assertEqual(progress.read_specs(self.root,self.root),before)
        self.assertEqual(before,{'001-demo':{'T001':True}})

    def test_copies_count_each_task_once_and_only_until_it_arrives(self):
        self.repo('- [ ] T001\n- [ ] T002\n- [ ] T003')
        a,b=self.tree('a'),self.tree('b')
        self.assertEqual(progress.report(self.root)['copies'],{})
        self.write(a,'001-demo','- [x] T001\n- [x] T002\n- [ ] T003')
        self.write(b,'001-demo','- [x] T001\n- [ ] T002\n- [ ] T003')
        self.write(b,'002-otra','- [x] T001')
        self.assertEqual(progress.report(self.root)['copies'],{'001-demo':2,'002-otra':1})
        self.write(self.root,'001-demo','- [x] T001\n- [ ] T002\n- [ ] T003')
        self.assertEqual(progress.report(self.root)['copies'],{'001-demo':1,'002-otra':1})

    def test_task_reopened_in_main_is_not_pending_arrival(self):
        self.repo('- [x] T001\n- [ ] T002')
        self.tree('a')
        self.write(self.root,'001-demo','- [ ] T001\n- [ ] T002')
        self.assertEqual(progress.report(self.root)['copies'],{})

    def test_behind_folder_uses_downloaded_ref(self):
        self.repo('- [ ] T001\n- [ ] T002\n- [ ] T003')
        a=self.tree('a')
        self.write(a,'001-demo','- [x] T001\n- [x] T002\n- [ ] T003')
        self.git(a,'commit','-am','avance')
        ref=progress.git(a,'rev-parse','HEAD').decode().strip()
        self.write(a,'001-demo','- [x] T001\n- [x] T002\n- [x] T003')
        self.assertEqual(progress.read_ref(self.root,ref),{'001-demo':{'T001':True,'T002':True,'T003':False}})
        self.assertEqual(progress.report(self.root)['copies'],{'001-demo':3})
        self.assertEqual(progress.report(self.root,ref)['copies'],{'001-demo':1})
        self.assertEqual(progress.report(self.root,ref,['001-demo'])['copies'],{'001-demo':1})
        with self.assertRaises(ValueError):
            progress.report(self.root,'--output=x')

    def test_without_git_copies_are_unknown_but_daily_works(self):
        self.write(self.root,'001-demo','- [x] T001')
        with patch.object(progress,'git',side_effect=subprocess.CalledProcessError(128,'git')):
            self.assertIsNone(progress.report(self.root)['copies'])


if __name__=='__main__':
    unittest.main()
