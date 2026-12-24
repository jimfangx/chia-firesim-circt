from pathlib import Path
import datetime,hashlib,json,subprocess,shutil
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-print-binding';src=r/'sims/firesim/sim/goldengate-circt'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((w/'build-status.json').read_text());assert build['returncode']==0 and build['unchanged_during_build'];assert json.loads((w/'ctest-status.json').read_text())['returncode']==0
for p,d in build['source_sha256'].items():assert sha(p)==d
before=json.loads((w/'before-verification.json').read_text());assert before['returncode']==0 and sha(before['binary'])==before['binary_sha256']
binary=r/'.local/goldengate-circt-tests/goldengate-print-binding-test';out=w/'after';out.mkdir(exist_ok=True)
for name,args in [('queued',[out/'binding.mlir']),('raw',['--unbuffered-print-binding',out/'raw-binding.mlir'])]:
 cmd=[str(binary)]+list(map(str,args))
 with (out/(name+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(name,p.returncode)
products=[]
for name,digest in before['products'].items():
 a=w/'before'/name;b=out/name;assert sha(a)==sha(b)==digest,('queued product changed',name)
 products.append(dict(before=str(a),after=str(b),sha256=digest))
assert '64 token/stream backpressure evaluations' in (out/'raw.log').read_text()
epoch=w/'epochs'/sha(binary);epoch.mkdir(parents=True,exist_ok=False);files=[]
for p in [p for p in src.rglob('*') if p.is_file() and (p.suffix in ['.cpp','.h','.md','.cmake'] or p.name=='CMakeLists.txt')]+[binary,w/'build.py',Path(__file__)]:
 d=epoch/'files'/p.relative_to(r);d.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,d);assert sha(d)==sha(p);files.append(dict(original=str(p),snapshot=str(d),sha256=sha(p)))
(epoch/'manifest.json').write_text(json.dumps(dict(files=files),indent=2)+'\n')
proof=dict(passed=True,scope='Unbuffered Print host composition and real token binding, with all retained channel/constructor checks; raw control/stream ports exposed before CPU queues. No automatic stream catalog or platform attachment yet.',unit_suites=4,raw_host_parameterizations=2,raw_token_stream_evaluations=64,queued_byte_identical_products=len(products),queued_products=products,source_executable_archive=str(epoch/'manifest.json'),source_executable_archive_sha256=sha(epoch/'manifest.json'),native_source_sha256=build['source_sha256'],production_automatic_catalog_complete=False,driver_raw_header_support_complete=False,vitis_compile_baseline_supported=False,full_matrix_complete=False,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
evidence=[w/n for n in ['build-status.json','ctest-status.json','ctest-detail.log','before-verification.json','after/raw.log','after/raw-binding.mlir']];proof['evidence_sha256']={str(p):sha(p) for p in evidence};(w/'verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Raw Print binding verified; queued products unchanged',len(products),flush=True)
