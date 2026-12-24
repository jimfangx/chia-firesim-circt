from pathlib import Path
import collections,hashlib,json,re,subprocess,time
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-host'
def load(p):return json.loads(Path(p).read_text())
def sha(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
compiler=load(work/'compiler.json');native=load(work/'native-test.json');egress=load(root/'.local/config-matrix/multi-fased-egress/native-test.json')
for tool in [compiler,native,egress]:assert sha(tool['path'])==tool['sha256']
rows=[];seen=set()
while len(seen)<10:
 for receipt in sorted((work/'validated/progress').glob('*/result.json')):
  if receipt in seen:continue
  seen.add(receipt);d=load(receipt);dram=d['settings']['memory'].startswith(('FCFS','FRFCFS'));expected='multiple FASED DRAM timing pipelines are unsupported' if dram else 'multiple FASED host-memory source arbitration is unsupported';assert d['returncode']==1 and expected in d['stderr_tail'] and d['compiler_sha256']==compiler['sha256'],(d['name'],d['stderr_tail'])
  source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
  for n,h in d['inputs'].items():assert sha(source.parent/n)==h
  phase='write-egress' if dram else 'host-memory-buffer';candidate=receipt.parent/'candidate';snapshot=candidate/f'post-fame-fased-{phase}.mlir';retained=load(candidate/f'post-fame-fased-{phase}-all.json');original=load(source.parent/'FireSim.anno.json')
  def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
  assert not (constructors(original)-constructors(retained)),'source bridge/clock constructor changed'
  for n,h in d['debug_snapshots'].items():assert sha(candidate/n)==h
  assert len(d['debug_snapshots'])==(1 if dram else 2)
  output=work/'production-probes'/receipt.parent.name;output.mkdir(parents=True,exist_ok=True);report=output/'models.json';tool=egress if dram else native
  cmd=[tool['path'],'--check-production']+([str(source.parent/'FireSim.anno.json')] if dram else [])+[str(snapshot),str(report)]
  with (output/'check.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
  actual=load(report);keys=[a['widgetConstructorKey'] for a in original if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];count=len(keys);assert actual['passed'] and actual['model_count']==count
  if dram:assert actual['source_constructors_preserved'] and actual['exact_helper_body_matches']==3*count
  else:
   assert actual['exact_helper_body_matches']==7*count+sum(k['axi4Widths']['dataBits']!=64 for k in keys)
   assert actual['host_pipeline_routes']==4*count and actual['nasti_axi_leaf_checks']==39*count
   # Independent FPGATop allocation from original source constructors. Shared
   # names combine bounds, then sort unrounded size/name descending and page-round.
   regions={}
   for key in keys:
    name=key['memoryRegionName'];sets=key['axi4Edge']['address'];lo=min(s['base'] for s in sets);hi=max(s['base']|s['mask'] for s in sets)
    r=regions.setdefault(name,[lo,hi]);r[0]=min(r[0],lo);r[1]=max(r[1],hi)
   allocated={};cursor=0
   for name,(lo,hi) in sorted(regions.items(),key=lambda p:(p[1][1]-p[1][0]+1,p[0].encode('utf-16-be')),reverse=True):
    allocated[name]={'virtual_base':lo,'virtual_bound':hi,'host_base':cursor,'offset':cursor-lo};cursor+=(hi-lo+1+4095)&~4095
   for i,(key,model) in enumerate(zip(keys,actual['models'])):
    assert model['index']==i and model['region']==key['memoryRegionName']
    for n,h in allocated[model['region']].items():assert model[n]==h,(d['name'],i,n,model[n],h)
    for n,srcname in [('address_bits','addrBits'),('id_bits','idBits'),('data_bits','dataBits')]:assert model[n]==key['axi4Widths'][srcname]
   actual['independent_source_region_allocation_preserved']=True
  rows.append({'name':d['name'],'models':count,'through_host_buffer':not dram,'receipt':str(receipt),'receipt_sha256':sha(receipt),'snapshot':str(snapshot),'snapshot_sha256':sha(snapshot),'report':str(report),'report_sha256':sha(report),'original_source_and_clock_constructors_preserved':True,'command':cmd,'tool_sha256':tool['sha256'],'exact_helper_body_matches':actual['exact_helper_body_matches'],'host_pipeline_routes':actual.get('host_pipeline_routes',0),'nasti_axi_leaf_checks':actual.get('nasti_axi_leaf_checks',0)});print(d['name'],actual,flush=True)
 if len(seen)<10:time.sleep(2)
assert len(rows)==10 and sum(r['models'] for r in rows)==32 and sum(r['models'] for r in rows if r['through_host_buffer'])==16
record={'passed':True,'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'original_target_profile_probes':10,'actual_models':32,'latency_host_models':16,'latency_exact_helper_body_matches':sum(r['exact_helper_body_matches'] for r in rows if r['through_host_buffer']),'latency_host_pipeline_routes':sum(r['host_pipeline_routes'] for r in rows),'latency_nasti_axi_leaf_checks':sum(r['nasti_axi_leaf_checks'] for r in rows),'scope':'Sixteen original latency-profile models pass independent NASTI/AXI attachment, shared-region translation, deinterleaving and host buffers, stopping explicitly before multiple-source arbitration. Sixteen original DDR models retain the prior combined timing guard and use the previous immutable egress oracle. All original bridge and clock constructors are preserved. These are partial compiler pipeline audits, not complete multiple-model simulator compiles.','full_multiple_fased_supported':False,'rows':rows};(work/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))
