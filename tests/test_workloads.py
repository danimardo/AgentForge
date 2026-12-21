from unittest import TestCase
from unittest.mock import Mock
from pathlib import Path
from audit.workloads import classify, inspect_command, BUILD, TEST, DEV


class Workloads(TestCase):
    def test_batch(self):
        for name,args,kind in [('node',['C:/node_modules/@tauri-apps/cli/tauri.js','build'],BUILD),
                               ('node',['./node_modules/vitest/vitest.mjs','run'],TEST),
                               ('python',['-m','pytest'],TEST),('go',['test','./...'],TEST),
                               ('dotnet',['build'],BUILD),('bun',['test'],TEST)]:
            self.assertEqual(classify(name,args),kind)

    def test_dev_and_unknown(self):
        for args in [['./node_modules/vite/bin/vite.js','dev'],['--test','--watch']]:
            self.assertEqual(classify('node',args),DEV)
        for args in [['bridge.js','build'],['index.js','test'],['npx-cli.js','test'],['-e','build']]:
            self.assertIsNone(classify('node',args))

    def test_scope_before_reading_args(self):
        proc=Mock()
        proc.username.return_value='user'
        proc.cwd.return_value=str(Path.cwd())
        self.assertIsNone(inspect_command(proc,'node',[],'user'))
        self.assertIsNone(inspect_command(proc,'node',[Path.cwd()],'other'))
        proc.cmdline.assert_not_called()
