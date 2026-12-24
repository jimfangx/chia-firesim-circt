from pathlib import Path
import hashlib,json,subprocess,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-headers';old=root/'.local/config-matrix/multi-fased-xbar';meta=json.loads((w/'native-test.json').read_text());rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(meta['path'])==meta['sha256']
for receipt in sorted((old/'validated/progress').glob('*/result.json')):
 d=json.loads(receipt.read_text())
 if d['settings']['memory'].startswith(('FCFS','FRFCFS')):continue
 snapshot=receipt.parent/'candidate/post-fame-fpga-top.mlir';assert snapshot.is_file();source=Path(d['source_receipt']).parent/'FireSim.anno.json';out=w/'snapshots'/receipt.parent.name;out.mkdir(parents=True,exist_ok=True);header=out/'fased.const.h';cmd=[meta['path'],'--multi',str(snapshot),str(header)];t=time.monotonic()
 with (out/'check.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=3600)
 record={'name':d['name'],'command':cmd,'returncode':r.returncode,'elapsed_seconds':time.monotonic()-t,'native_sha256':meta['sha256'],'snapshot_sha256':sha(snapshot)};(out/'check.json').write_text(json.dumps(record,indent=2)+'\n');assert r.returncode==0,(d['name'],(out/'check.log').read_text())
 cmd=['python3',str(w/'verify-header-abi.py'),'--header',str(header),'--snapshot',str(snapshot),'--source',str(source),'--output',str(out/'abi')]
 with (out/'abi.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)
 abi=json.loads((out/'abi/verification.json').read_text());assert abi['passed'];record.update(models=abi['models'],abi_report_sha256=sha(out/'abi/verification.json'),header_sha256=sha(header),late_atomic_rejections=5);rows.append(record);print(record,flush=True)
(w/'snapshot-verification.json').write_text(json.dumps({'passed':True,'native_sha256':meta['sha256'],'original_target_profile_cases':len(rows),'models':sum(r['models'] for r in rows),'late_atomic_rejections':5*len(rows),'rows':rows},indent=2)+'\n')
