from pathlib import Path
import hashlib,json
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;parent=base/'cospike-empty-control-integration-v2-20261123';load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for block in iter(lambda:f.read(4*1024*1024),b''):h.update(block)
 return h.hexdigest()
pins={str(Path(__file__)):D(__file__)}
def check(p,h):assert D(p)==h,(p,h);pins[str(p)]=h
def proof(p):
 d=load(p);check(p,D(p))
 for n,h in d.get('input_sha256',{}).items():check(n,h)
 return d
qualified=proof(parent/'qualified-verification.json')
for version in qualified['input_versions']:check(version['resolved'],version['sha256'])
queue=load(out/'verification.json');assert queue['status']=='terminal_remaining8_original_Cospike_platforms_require_independent_audit'
assert len(queue['rows'])==8 and len({r['platform'] for r in queue['rows']})==8
capacity2=proof(base/'cospike-source-capacity-audit-20261123/verification-v2.json');capacityC=proof(base/'cospike-corigin-capacity-current-source-20261123/verification.json')
assert capacity2['unchanged_target_requested_bytes']==capacityC['unchanged_target_requested_bytes']==1<<34
assert capacity2['decision']==capacityC['decision']=='source_platform_capacity_incompatible'
capacities={p:capacity2['original_platform_parameters'][p]['total_bytes'] for p in ['nitefury','vcu118']};capacities['corigin']=capacityC['original_platform_parameters']['total_bytes'];assert capacities=={'nitefury':1<<30,'vcu118':1<<32,'corigin':1<<33}
rows=[]
for platform in ['f2','vitis','u200','u250','u280','f1','v80','vcu118','nitefury','corigin']:
 p=(parent if platform in ['f2','vitis'] else out)/platform/'verification.json';d=proof(p);assert d['platform']==platform and d['target']=='firechip.chip.FireSimLargeBoomCospikeConfig'
 assert d['compiler']['sha256']==qualified['compiler_sha256'] and d['original_widths']['retireWidth']==3 and d['original_channels']==29
 if platform in capacities:
  assert d['native_returncode']!=0 and d['status']=='failed_native_original_Cospike_production'
  assert any('LoadMem allocation exceeds physical host memory capacity' in line for line in d['error_lines'])
  rows.append(dict(platform=platform,classification='source_platform_capacity_incompatible',requested_bytes=1<<34,source_capacity_bytes=capacities[platform],native_receipt=str(p),native_receipt_sha256=D(p)))
 else:
  assert d['status'].startswith('passed_') and d['native_returncode']==d['SDK_returncode']==d['RTL_returncode']==0 and d['resource_status']=='passed'
  rows.append(dict(platform=platform,classification='passed_native_SDK_resources_full_RTL',native_receipt=str(p),native_receipt_sha256=D(p)))
assert len(rows)==10 and sum(r['classification'].startswith('passed_') for r in rows)==7
record=dict(status='passed_independent_original_Cospike_ten_platform_baseline_qualification_seven_successes_three_source_capacity_incompatibilities',compiler_sha256=qualified['compiler_sha256'],rows=rows,verified_artifacts=len(pins),input_sha256=pins,scope='Original complete BOOM Cospike 16GiB/retire3/29channel target retained across ten actual production empty-control integration baseline attempts. Seven full native/SDK/resources/RTL consumer passes; three source-backed physical capacity failures remain incompatible default cells, never successful compiles or global target exclusions. Source128000cycle empty-control equivalence and focused/live-route/ordinary-regression proof linked. Other FireSim options/configs, runtime, FPGA and complete matrix remain pending.',full_matrix_complete=False)
assert not (out/'all10-verification.json').exists();(out/'all10-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],len(pins),flush=True)
