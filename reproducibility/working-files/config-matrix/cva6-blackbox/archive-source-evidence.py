from pathlib import Path
import datetime,hashlib,io,json,tarfile
root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox';compiler=json.loads((work/'compiler.json').read_text());epoch=work/'epochs'/compiler['sha256']
receipts=[work/name for name in ['automatic-catalogue-verification.json','catalogue-probe-verification.json','catalogue-probe-build.json','catalogue-unit-status.json','catalogue-unit-binding.json','typed-candidate-verification.json','typed-fame-probe/verification.json','rtl-sensitivity/verification.json','fame-probe/rtl-verification.json','stock/fame-probe/rtl-verification.json','stock/high-address/rtl-verification.json','analysis-v2/loop-environment-verification.json','analysis-v2/semantic-verification.json','analysis-v2/cva6-verification.json','analysis-v2/exact-parameter-verification.json','analysis-v2/async-reset-audit.json','analysis-v2/synthesis-verification.json','stock/exact-parameter-verification.json','stock/synthesis-verification.json','typed-contract.json','stock/typed-contract.json','variant-verification.json','stock/f2-native/result.json','epochs/7c84ccf9d87498638c88c27e5b6744604e53007ef8e90a29e580f53bd8289f21/source-archive.json']]
assert all(p.is_file() for p in receipts)
files=set();queued=[];seen=set();external={}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def add(p):
 p=Path(p)
 if not p.is_absolute():p=root/p
 if not p.is_file() or not p.is_relative_to(root):return
 if p.suffix not in ['.py','.cpp','.h','.json','.xml','.sv','.v','.fir','.tree','.log','.gz','.md']:return
 if p not in files:
  files.add(p)
  if p.suffix=='.json' and not p.name.endswith(('.tree.json','.meta.json')):queued.append(p)
def walk(value):
 if isinstance(value,dict):
  if isinstance(value.get('path'),str) and isinstance(value.get('sha256'),str):
   p=Path(value['path'])
   if p.is_file():assert sha(p)==value['sha256'],p;external[str(p)]=value['sha256']
  for key,v in value.items():
   if key=='sha256' and isinstance(v,dict):
    for name,h in v.items():
     p=Path(name)
     if p.is_file() and isinstance(h,str) and len(h)==64:assert sha(p)==h,p;add(p)
   walk(v)
 elif isinstance(value,list):
  for v in value:walk(v)
 elif isinstance(value,str) and (value.startswith(str(root)) or value.startswith('.local/config-matrix/')):add(Path(value))
for p in receipts:add(p)
for p in work.glob('*.py'):add(p)
for p in (work/'analysis-v2').glob('*.py'):add(p)
for p in [work/'emit-fame-probe.cpp',work/'emit-fame-catalogue-probe.cpp',epoch/'verified-sources.tar.gz',epoch/'source-archive.json',work/'epochs/7c84ccf9d87498638c88c27e5b6744604e53007ef8e90a29e580f53bd8289f21/verified-sources.tar.gz',work/'semantics/Semantic.sv',work/'toy/interface.sv',work/'toy-mixed/interface.sv']:add(p)
while queued:
 p=queued.pop()
 if p in seen:continue
 seen.add(p)
 walk(json.loads(p.read_text()))
print('Collected',len(files),'source/evidence files',flush=True)
archive=work/'source-evidence.tar.gz';manifest={}
with tarfile.open(archive,'w:gz') as tar:
 for p in sorted(files):
  data=p.read_bytes();name=str(p.relative_to(root));manifest[name]=hashlib.sha256(data).hexdigest();info=tarfile.TarInfo(name);info.size=len(data);info.mtime=0;tar.addfile(info,io.BytesIO(data))
record=dict(passed=True,compiler=compiler,files=len(manifest),source_bytes=sum(p.stat().st_size for p in files),archive_sha256=sha(archive),file_sha256=manifest,verified_external_binaries=external,created_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='Source/compiler snapshots, original RTL, flattened source trees, exact parameter and reset analyses, loop regression, native FAME RTL/testbenches, complete automatic compiler comparisons and conservative rejection evidence. Build objects are excluded. Running regression outputs are excluded; full matrix completion is not claimed.')
(work/'source-evidence-archive.json').write_text(json.dumps(record,indent=2)+'\n');print('PASS source evidence archive',record['files'],'files',record['source_bytes'],'bytes')
