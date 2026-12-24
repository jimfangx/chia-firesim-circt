from pathlib import Path
import json,hashlib,subprocess,time,shutil,datetime
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;src=root/'sims/firesim/sim/goldengate-circt';build=root/'.local/goldengate-circt-tests';load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as stream:
  for b in iter(lambda:stream.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
j=load(out/'catalog-verification.json');assert j['status']=='installed_exact_source_Ara_catalog_two_complete_parameter_signatures' and all(D(p)==h for p,h in j['updated_sources'].items());manifest={}
for p in src.rglob('*'):
 if not p.is_file() or any(part in ['.git','__pycache__'] for part in p.relative_to(src).parts):continue
 relative=p.relative_to(src);dest=out/'source-after'/relative;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(p,dest);manifest[str(relative)]=D(p)
(out/'source-after.json').write_text(json.dumps(manifest,indent=2)+'\n');protected={str(root/'.classpath_cache/firechip.jar'):'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499',str(build/'goldengate-print-binding-test'):'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'};assert all(D(p)==h for p,h in protected.items());command=[str(root/'.conda-env/bin/cmake'),'--build',str(build),'--parallel','2','--target','goldengate-circt','goldengate-external-dependency-test','goldengate-comb-dependency-test'];record=dict(command=command,source_sha256=manifest,protected_sha256=protected,started_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat());(out/'build-start.json').write_text(json.dumps(record,indent=2)+'\n');start=time.monotonic()
with (out/'build.log').open('w') as log:r=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
record.update(returncode=r.returncode,seconds=round(time.monotonic()-start,3),completed_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat(),inputs_unchanged=all(D(src/p)==h for p,h in manifest.items()),protected_preserved=all(D(p)==h for p,h in protected.items()));(out/'build-result.json').write_text(json.dumps(record,indent=2)+'\n');assert record['inputs_unchanged'] and record['protected_preserved'];print('native build terminal',r.returncode,record['seconds'],flush=True)
if r.returncode:raise SystemExit(r.returncode)
binary=build/'goldengate-circt';sha=D(binary);dest=out/('goldengate-circt-'+sha);shutil.copyfile(binary,dest);dest.chmod(binary.stat().st_mode);compiler=dict(path=str(dest),sha256=sha,source_build_receipt=str(out/'build-result.json'),source_build_receipt_sha256=D(out/'build-result.json'),scope='Based on1cd6; exact original pragma-preserving complete dual-profile Ara resource and both2/4lane original source ABI signatures in automatic catalog. Original physical/simulation source code preserved; source-backed dependency overapproximation and glitch-free clock provenance, all ports and parameters validated. Native tests/whole-target/SDK/RTL/runtime/platform/option recovery still pending.',full_matrix_complete=False);(out/'compiler.json').write_text(json.dumps(compiler,indent=2)+'\n');print('frozen',sha,flush=True)
