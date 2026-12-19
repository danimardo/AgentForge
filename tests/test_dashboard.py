from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import tempfile
import threading
import time
from audit import resources, dashboard
from plugin import projects


class DashboardTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for module in (resources,dashboard):
            mock = patch.object(module,'folder',return_value=self.root)
            mock.start()
            self.addCleanup(mock.stop)
        self.db = resources.connect()
        self.addCleanup(self.db.close)
        projects.schema(self.db)
        self.done = threading.Event()
        self.path = self.root/'dashboard.json'
        self.ui = dashboard.Dashboard(self.path,self.done)
        project = self.root/'App'
        project.mkdir()
        (project/'.git').mkdir()
        resources.register(self.db,project)
        self.ui.remember(self.db)

    def test_persistence_expiry_pin_and_reset(self):
        self.ui.change(self.db,dict(action='priority',project='App',priority='preferred',hours=4))
        self.ui.change(self.db,dict(action='pin',project='App',pinned=True))
        ui = dashboard.Dashboard(self.path,self.done)
        now = time.time()
        overview = ui.overview('App',{},now)
        self.assertEqual(overview['priority'],'preferred')
        self.assertAlmostEqual(overview['expires'],now+14400,delta=2)
        future = ui.overview('App',{},now+15*86400)
        self.assertEqual(future['priority'],'normal')
        self.assertFalse(future['inactive'])
        self.ui.change(self.db,dict(action='pin',project='App',pinned=False))
        self.assertTrue(self.ui.overview('App',{},now+15*86400)['inactive'])
        self.ui.change(self.db,dict(action='reset'))
        self.assertFalse(self.ui.config['priorities'])

    def test_incident_resolution(self):
        now = int(time.time())
        def record(key,code,number):
            self.db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                (str(number),'App',now-100+number,'verificacion','001','test',key,0,1,1,code))
            self.ui.refresh_health(self.db,now)
            return self.ui.overview('App',{},now)['status']
        self.assertEqual(record('A',1,1),'orange')
        self.assertEqual(record('A',1,2),'red')
        self.assertEqual(record('B',0,3),'red')
        self.assertEqual(record('A',0,4),'green')
        self.assertEqual(self.ui.overview('App',{},now+3600)['status'],'gray')
        self.assertEqual(resources.report(self.db,now-200,now)['projects']['App']['failed'],2)

    def test_discovery_consent_and_depth(self):
        for name in ('one/two','other/two/deep','node_modules/no','target/no','.cache/no'):
            (self.root/name/'.git').mkdir(parents=True)
        other = str(self.root/'one'/'two')
        self.ui.found,failed = dashboard.search([str(self.root)],set(),self.done)
        self.assertFalse(failed)
        self.assertEqual(self.ui.candidates(self.db),[other])
        self.ui.change(self.db,dict(action='ignore',path=other))
        self.assertFalse(self.ui.candidates(self.db))
        with self.assertRaises(ValueError):
            self.ui.change(self.db,dict(action='monitor',path=other))
        self.ui.change(self.db,dict(action='restore',path=other))
        self.ui.change(self.db,dict(action='monitor',path=other))
        self.assertFalse(self.ui.candidates(self.db))
        self.assertEqual(self.db.execute('select count(*) from projects').fetchone()[0],2)

    def test_invalid_settings(self):
        for data in [dict(action='priority',project='App',priority='preferred',hours=3),
                     dict(action='pin',project='bad',pinned=True),dict(action='roots',roots=['../']),
                     dict(action='monitor',path=str(self.root)),dict(action='startup',enabled='true')]:
            with self.assertRaises(ValueError):
                self.ui.change(self.db,data)

    def test_usage(self):
        group = dict(calls=2,input=45,output=5,input_n=2,output_n=2,cache=12)
        info = dict(tokens={'principal':group})
        self.assertEqual(self.ui.overview('App',info,time.time())['tokens'],50)
        group['input_n']=1
        self.assertIsNone(self.ui.overview('App',info,time.time())['tokens'])

    def test_local_settings_endpoint(self):
        import http.client
        import json
        from audit.observer import HTTPServer, Local
        with HTTPServer(('127.0.0.1',0),Local) as server:
            server.registry = self.db
            server.dashboard = self.ui
            server.timeout = 2
            host = '%s:%s'%server.server_address
            headers = {'Content-Type':'application/json','X-AgentForge':'settings'}
            def post(origin, hours=4):
                client = http.client.HTTPConnection(*server.server_address,timeout=2)
                try:
                    body = json.dumps(dict(action='priority',project='App',priority='background',hours=hours))
                    client.request('POST','/settings',body,{**headers,'Origin':origin})
                    server.handle_request()
                    return client.getresponse().status
                finally:
                    client.close()
            self.assertEqual(post('http://other.invalid'),403)
            self.assertEqual(post('http://'+host,5),400)
            self.assertEqual(self.ui.config['priorities'],{})
            self.assertEqual(post('http://'+host),204)
            self.assertEqual(self.ui.overview('App',{},time.time())['priority'],'background')
