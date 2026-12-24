"""Exercise the runner with synthetic outcomes in a temporary directory."""
import contextlib,io,unittest
from unittest.mock import patch
import run as runner
from common import *
class PlanTest(unittest.TestCase):
    def test_coverage(self):
        x=read(HERE/'manifest.json')
        self.assertEqual(Counter((r['target'],r['platform'],r['reason']) for r in gaps),
            Counter((r['case']['target'],r['case']['platform'],r['previous']) for r in x['tests']))
        self.assertEqual(Counter(r['kind'] for r in x['tests']),{'frontend':72,'memory':42,'clock':15})
        self.assertEqual(Counter(Counter(r['dependency'] for r in x['tests'] if r['dependency']).values()),{6:12,1:42})
        for r in x['tests']:
            if r['kind']=='memory':self.assertEqual(r['requested_bytes'],r['available_bytes'])
    def test_blocked_and_resume(self):
        x=read(HERE/'manifest.json')
        with tempfile.TemporaryDirectory() as tmp,contextlib.redirect_stdout(io.StringIO()):
            d=Path(tmp)
            for r in x['tests']:
                r['work']=str(d/str(r['index']))
                if r['dependency']:
                    r['input_dir']=str(d)
            write(d/'result.json',{})
            def fake_frontend(spec,env):
                n=spec['expected_bytes']
                if 'Radiance' in spec['target'] or n is None:return 'elaboration_failed',None
                return 'ready',n
            def fake_compile(row,env):
                out=Path(row['work'])/'candidate'
                out.mkdir(parents=True)
                if row['kind']=='clock':
                    ann=read(Path(row['input_dir'])/'FireSim.anno.json')
                    write(out/'post-bridge-extraction-all.json',ann if row['index'] else [])
                return dict(status='audited',audit={})
            with patch.object(runner,'RUN',d),patch.object(runner,'frontend',side_effect=fake_frontend) as fe,patch.dict(runner.previous,execute=fake_compile):
                runner.run(x,'clock')
                runner.run(x,'all')
                runner.run(x,'all')
                self.assertEqual(fe.call_count,54)
                results=[e for e in lines(d/'ledger.jsonl') if e['event']!='started']
                self.assertEqual(len(results),129)
                self.assertEqual(Counter(e['status'] for e in results),{'blocked':72,'audited':56,'failed':1})
                self.assertIn('TracerV',results[0]['diagnostic'])
if __name__=='__main__':unittest.main()
