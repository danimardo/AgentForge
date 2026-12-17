from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from plugin import progress


class Progress(unittest.TestCase):
    def test_only_lexvox_ids(self):
        r=progress.summarize('## Fase 1: Inicio\n- [x] T01a ejemplo\n- [ ] T1234\n- [x] nota\n+ [x] T20')
        self.assertEqual((r['done'],r['total']),(1,2))
        self.assertEqual(r['phases'][0]['name'],'Fase 1: Inicio')

    def test_worktree_and_branch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            work=root/'.claude/worktrees/test'
            for folder in (root,work):
                (folder/'specs/001-demo').mkdir(parents=True)
            (root/'progreso.ps1').write_text('Get-TaskLines bestDone worktrees')
            local=root/'specs/001-demo/tasks.md'
            local.write_text('- [ ] T001')
            (work/'specs/001-demo/tasks.md').write_text('- [x] T001')
            def git(cwd,*args,stdin=None):
                if args[0]=='rev-parse':
                    return str(root/'.git').encode()
                if args[0]=='for-each-ref':
                    return b'refs/heads/002-new\n'
                return b'sha blob 10\n- [x] T010\n'
            with patch.object(progress,'git',git):
                r=progress.scan(work)['specs']
                self.assertEqual([s['source'] for s in r],['Worktree test','Rama 002-new'])
                local.write_text('- [X] T001')
                self.assertEqual(progress.scan(root)['specs'][0]['source'],'Raíz principal')
