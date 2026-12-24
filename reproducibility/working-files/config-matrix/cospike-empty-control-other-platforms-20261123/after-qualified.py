from pathlib import Path
import json,hashlib,subprocess,time
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;parent=base/'cospike-empty-control-integration-v2-20261123';load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
record=dict(status='waiting_for_independent_original_F2_Vitis_and_four_whole_regression_audit',producer_sha256=D(__file__),rows=[],full_matrix_complete=False,scope='Remaining8 original BOOM Cospike platform baselines with original16GiB/retire3/29channels unchanged. Frozen production empty-control endpoint integration; native success requires real SDK/resources/fullRTL consumers. Capacity failures retained as failures pending independent source-backed classification. No options, runtime, FPGA or wholematrix claim.')
p=out/'verification.json';assert not p.exists()
def save():p.write_text(json.dumps(record,indent=2)+'\n')
save();qualified=parent/'qualified-verification.json'
while not qualified.exists():time.sleep(10)
d=load(qualified);assert d['status'].startswith('passed_independent_original_Cospike_empty_control_')
for version in d['input_versions']:assert D(version['resolved'])==version['sha256']
compiler=parent/'compiler.json';assert D(load(compiler)['path'])==load(compiler)['sha256']
record.update(status='running_remaining8_original_Cospike_platforms',qualified_parent_sha256=D(qualified),compiler=load(compiler));save()
for platform in ['u200','u250','u280','f1','v80','vcu118','nitefury','corigin']:
 directory=out/platform;row=dict(platform=platform,status='running');record['rows'].append(row);save()
 with (directory/'run.log').open('w') as log:r=subprocess.run(['python3',str(directory/'run.py'),str(compiler)],cwd=root,stdout=log,stderr=subprocess.STDOUT)
 receipt=directory/'verification.json';row.update(command_returncode=r.returncode,status=load(receipt)['status'] if receipt.exists() else 'harness_failed_before_receipt',verification=str(receipt));save();print(platform,row['status'],r.returncode,flush=True)
record['status']='terminal_remaining8_original_Cospike_platforms_require_independent_audit';save();print(record['status'],flush=True)
