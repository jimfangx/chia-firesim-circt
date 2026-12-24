from pathlib import Path
import collections,datetime,hashlib,json,shutil,subprocess,sys,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def digest(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
def read_optional(p):
 try:return load(p)
 except (FileNotFoundError,json.JSONDecodeError):return {}
compilerpath=base/'fame-completion-batch-20261123/compiler.json';compiler=load(compilerpath)
inventory=base/'tacit-canonical-frontend-reproduction-20261123/inventory.json';manifest=load(inventory)
assert len(manifest['targets'])==237
assert digest(compiler['path'])==compiler['sha256']=='3c718da3fb54b62c0328728048ecccfe84f109ca2342d7fdf3fbb02e1fce9453'
target=next(t for t in manifest['targets'] if t['name']=='chipyard.RadianceFP16ClusterConfig')
platforms=['f2','u200','u250','u280','vcu118','corigin','v80','vitis','f1','nitefury']
assert set(platforms)==set(manifest['platforms'])
pins={str(p):digest(p) for p in [Path(__file__),compilerpath,inventory,Path(manifest['frontend'])]}
record=dict(status='waiting_for_original_FP16_F2_consumers_and_latest_large64_verification',compiler=compiler,input_sha256=pins,platforms=platforms,full_matrix_complete=False,scope='Full original eight-core FP16 Radiance, original16x16Gemmini32KiBaccumulator128KiBsharedmemory, unchanged237-record inventory and full source-faithful bridges. New3c7 frozen compiler. Wait for original e99 F2 SDK/resource/full RTL and complete latest original64core F2/Vitis validation. Reuse exact original current FP16 frontend bytes, preserving source annotations. Compile all ten platform baselines; independently compare all published F2 bytes to e99 except recorded filelist directory relocation. Source platform capacity rejections and all native/SDK/resources/RTL consumers need independent qualification; no runtime, FPGA, option-crossbar or fullmatrix pass.')
launchpath=out/'launch.json';assert not launchpath.exists()
def save():launchpath.write_text(json.dumps(record,indent=2)+'\n')
save()
f2proofpath=base/'radiance-FP16-current-F2-products-v3-20261123/verification.json';largepath=base/'fame-completion-batch-20261123/large64/verification.json'
while True:
 f2proof=read_optional(f2proofpath);large=read_optional(largepath)
 error_logs=[base/'radiance-FP16-current-F2-products-v3-20261123/run.log',base/'fame-completion-batch-20261123/large64-launcher.log']
 gate_exception=any(p.exists() and 'Traceback' in p.read_text() for p in error_logs)
 if gate_exception or f2proof.get('status','').startswith('failed') or large.get('status','').startswith('failed'):
  record.update(status='stopped_gate_verification_failed',FP16_status=f2proof.get('status'),large64_status=large.get('status'));save();raise SystemExit(1)
 if f2proof.get('status')=='passed_original_FP16_Radiance_F2_native_SDK_resources_and_full_RTL_consumer' and large.get('status')=='passed_original64core_MegaBOOMV4_F2_and_Vitis13_full_native_SDK_resources_RTL_consumers':break
 time.sleep(20)
for gate,path in [(f2proof,f2proofpath),(large,largepath)]:
 assert all(digest(p)==h for p,h in gate['input_sha256'].items())
 pins[str(path)]=digest(path)
parent=base/'radiance-FP16-current-F2-20261123';rowpath=next(parent.glob('rows/*/result.json'));row=load(rowpath)
assert row['target']==target['name'] and row['status']=='compiled' and row['platform']=='f2'
original=Path(row['input_dir']);cached=out/'inputs'/original.name;cached.mkdir(parents=True,exist_ok=False)
receipt=load(original/'result.json');assert receipt['status']=='elaborated' and not receipt['resources'] and receipt['configs']==target['configs']
for name,h in receipt['products'].items():
 assert digest(original/name)==h
 shutil.copy2(original/name,cached/name);assert digest(cached/name)==h
 pins[str(original/name)]=h;pins[str(cached/name)]=h
shutil.copy2(original/'result.json',cached/'result.json');pins[str(cached/'result.json')]=digest(cached/'result.json');pins[str(rowpath)]=digest(rowpath)
command=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),'--compiler',compiler['path'],'--output',str(out),'--target',target['name']]
for platform in platforms:command+=['--platform',platform]
command+=['--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800']
assert all(digest(p)==h for p,h in pins.items())
record.update(status='running_original_FP16_ten_latest_platform_baselines',command=command,parent_e99_native_receipt=str(rowpath),started_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat());save()
with (out/'native.log').open('w') as log:run=subprocess.run(command,cwd=root,stdout=log,stderr=subprocess.STDOUT)
rows=[load(p) for p in out.glob('rows/*/result.json')];assert len(rows)==10 and {r['platform'] for r in rows}==set(platforms)
f2=next(r for r in rows if r['platform']=='f2');assert f2['status']=='compiled'
a=Path(row['input_dir']).parent.parent/'rows'/row['row_id']/'candidate';b=out/'rows'/f2['row_id']/'candidate';assert set(row['products'])==set(f2['products'])
changes=[]
for name,h in row['products'].items():
 assert digest(a/name)==h and digest(b/name)==f2['products'][name]
 if name=='firrtl_black_box_resource_files.f':
  assert (b/name).read_bytes()==(a/name).read_bytes().replace(str(a).encode(),str(b).encode())
 elif h!=f2['products'][name]:changes.append(name)
record.update(status='finished_native_pending_independent_platform_and_product_audits',framework_returncode=run.returncode,row_counts=dict(collections.Counter(r['status'] for r in rows)),actual_rows=len(rows),F2_unexpected_product_changes=changes,finished_UTC=datetime.datetime.now(datetime.timezone.utc).isoformat());save()
assert not changes,changes
print(record['status'],record['row_counts'],flush=True)
