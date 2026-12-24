from pathlib import Path
import json,subprocess,time,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
D=matrix.digest;load=lambda p:json.loads(Path(p).read_text())
compiler=load(out/'compiler.json');assert D(compiler['path'])==compiler['sha256'] and load(out/'ctest-result.json')['returncode']==0
base=root/'.local/config-matrix/gcd-hls-busy-observer-20261122'
p=next(f for f in base.glob('rows/*/result.json') if (lambda r:r['platform']=='f2' and r['settings']['counter']=='WithAutoCounter')(load(f)))
old=load(p);assert old['status']=='compile_failed';src=Path(old['input_dir']);assert all(D(src/n)==h for n,h in old['inputs'].items())
cmd=old['command'].copy();cmd[0]=compiler['path'];dest=out/'whole-counter';assert not dest.exists();cmd[cmd.index('--output-dir')+1]=str(dest)
start=time.monotonic()
with (out/'whole-counter.log').open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
products,error=matrix.complete_files(dest,'f2') if r.returncode==0 else ({},'native failed')
record={'compiler':compiler,'command':cmd,'returncode':r.returncode,'seconds':time.monotonic()-start,'products':products,'output_error':error,'source_failure_receipt':str(p),'source_failure_receipt_sha256':D(p),'inputs':old['inputs'],'scope':'Single original935-definition HLS peripheral busy CSV counter plus assertions F2, exact formerly failing input. Native product verification only; direct combinational runtime and full SDK/resource checks are separate.','full_matrix_complete':False}
if r.returncode==0 and error is None:
 debug=load(dest/'post-debug-synthesis-all.json');events=[e for b in debug if b.get('widgetClass')=='midas.widgets.AutoCounterBridgeModule' for e in b['widgetConstructorKey']['eventMetadata'] if 'configmatrix_hls_busy_cycles' in e['label']];assert len(events)==1 and events[0]['width']==1;record['actual_csv_event']=events[0];record['status']='compiled'
else:record['status']='compile_failed'
matrix.write_json(out/'whole-counter-result.json',record);print('Original whole HLS CSV+asserts target',record['status'],round(record['seconds'],2),flush=True);raise SystemExit(r.returncode or bool(error))
