from pathlib import Path
import concurrent.futures,datetime,json,os,sys
root=Path.cwd();base=root/'.local/config-matrix';work=base/'cva6-blackbox';sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
compiler=json.loads((work/'compiler.json').read_text());assert matrix.digest(Path(compiler['path']))==compiler['sha256'];contract=work/'typed-contract.json'
inputs={}
for p in (base/'baseline-corigine-fased-ddr-mmio-current/inputs').glob('*/result.json'):
 d=json.loads(p.read_text())
 if 'CVA6' in d.get('target',''):inputs[d['target']]=(p,d)
jobs=[('chipyard.dmiCVA6Config','corigin','BaseCorigineMimicTurboGTConfig',[]),('chipyard.CVA6Config','f2','FRFCFS16GBQuadRankLLC4MB_BaseF2Config',['--enable-autocounter-csv']),('chipyard.CVA6Config','u250','FCFS8GBQuadRank_BaseXilinxAlveoU250Config',['--enable-autocounter-printf'])]
def run(job):
 target,platform,profile,flags=job;ref,source=inputs[target];out=work/'variants'/(target+'-'+platform)
 for n,h in source['products'].items():assert matrix.digest(ref.parent/n)==h
 cmd=[compiler['path'],str(ref.parent/'FireSim.fir'),'--annotation-file',str(ref.parent/'FireSim.anno.json'),'--output-dir',str(out/'candidate'),'--compile-baseline','--platform-config',profile,'--nic-mode=normal','--output-filename-base','FireSim-generated','--blackbox-contracts',str(contract)]+flags
 result=matrix.execute(cmd,out,7200,dict(os.environ));result.update(target=target,platform=platform,profile=profile,flags=flags,compiler_sha256=compiler['sha256'],contract_sha256=matrix.digest(contract),source_receipt=str(ref),source_receipt_sha256=matrix.digest(ref),inputs=source['products'])
 if result['returncode']==0:result['products'],error=matrix.complete_files(out/'candidate',platform);assert not error,error
 matrix.write_json(out/'result.json',result);print(target,platform,result['returncode'],result['stderr_tail'][-1000:],flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(run,jobs))
matrix.write_json(work/'variant-verification.json',dict(passed=all(r['returncode']==0 for r in rows),rows=rows,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()))
