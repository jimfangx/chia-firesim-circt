from pathlib import Path
import hashlib,json,subprocess,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
f2=base/'cospike-production-F2-v2-20261123/verification.json';whole=base/'cospike-count-integration-20261123/whole-verification.json';fidelity=base/'cospike-current-frontend-20261123/fidelity-verification.json'
record=dict(status='waiting_for_actual_F2_full_consumers_and_whole_regressions',producer_sha256=D(__file__),rows=[],full_matrix_complete=False,scope='Original BOOM Cospike remaining9 platform baselines on frozen ca89. Actual native success requires SDK/resources/fullRTL; source incompatibilities and unimplemented compiler features remain failed pending independent diagnosis. Never shrink memory/cores/trace or count attempted rows as compiled. This is baseline scope only, not FireSim options or final compiler replay.')
p=out/'verification.json'
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save()
while True:
 if f2.exists():
  d=load(f2)
  assert not d['status'].startswith('failed'),d
 if whole.exists():
  d=load(whole);assert not d['status'].startswith('failed'),d
 if f2.exists() and whole.exists() and load(f2)['status']=='passed_original_BOOM_Cospike_F2_native_SDK_resources_and_full_RTL' and load(whole)['status']=='passed_four_complete_native_comparisons_resources_SDK_and_full_RTL_consumers':break
 time.sleep(10)
assert load(fidelity)['status']=='passed_current99140_complete_original_Cospike_hardware_and_annotations_with_explicit_diagnostic_relocations'
for proof in [f2,whole,fidelity]:assert all(D(p)==h for p,h in load(proof)['input_sha256'].items())
compiler=base/'cospike-count-integration-20261123/compiler.json';assert D(load(compiler)['path'])==load(compiler)['sha256']
record.update(status='running_original_Cospike_remaining_platform_baselines',qualified_parents={str(p):D(p) for p in [f2,whole,fidelity,compiler]});save()
for platform in ['u200','u250','u280','vcu118','f1','nitefury','corigin','v80','vitis']:
 directory=out/platform;row=dict(platform=platform,status='running');record['rows'].append(row);save()
 with (directory/'run.log').open('w') as log:r=subprocess.run(['python3',str(directory/'run.py'),str(compiler)],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 row.update(command_returncode=r.returncode,status=load(directory/'verification.json')['status'] if (directory/'verification.json').exists() else 'harness_failed_before_receipt',verification=str(directory/'verification.json'));save();print(platform,row['status'],r.returncode,flush=True)
record['status']='terminal_original_Cospike_remaining_platform_baselines_require_independent_cell_audit';save();print(record['status'],flush=True)
