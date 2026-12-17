import json
from pathlib import Path
import tempfile
import unittest

from audit.simulate import compare, schedule, impacted


def fixture(name):
    return json.loads((Path(__file__).parents[1]/'examples'/(name+'.json')).read_text('utf8'))


class Simulations(unittest.TestCase):
    def test_quality(self):
        data=fixture('compare')
        self.assertEqual(compare(data)['net_elapsed_seconds'],5)
        self.assertEqual(compare(data)['net_input_output'],-40)
        data['runs'][1]['accepted']=False
        self.assertNotIn('net_elapsed_seconds',compare(data))
        data['runs'][1]['revision']='different'
        with self.assertRaises(ValueError):
            compare(data)

    def test_debt(self):
        data=fixture('schedule')
        r=schedule(data)
        self.assertEqual(r['launched'],0)
        self.assertEqual(len(r['debt']),4)
        self.assertEqual([x['id'] for x in r['jobs'] if x['reason']=='compatible'],['T2'])
        data['emergency']=True
        self.assertTrue(all(x['reason']=='pausa' for x in schedule(data)['jobs']))

    def test_selective(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            data=fixture('impact')
            for name in ['README.md','MANUAL.md']:
                (root/name).write_text('v1')
            data['previous']=impacted(data,root)['hashes']
            self.assertFalse(impacted(data,root)['rebuild_timeline'])
            (root/'MANUAL.md').write_text('v2')
            self.assertEqual(impacted(data,root)['changed'],['tutorial','montaje'])
            data['units'][0]['requires']=['montaje']
            with self.assertRaises(ValueError):
                impacted(data,root)
