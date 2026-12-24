from pathlib import Path
import collections,hashlib,json,math,re,subprocess,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar'
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
while not (w/'host-test.json').exists():time.sleep(2)
native=load(w/'host-test.json');compiler=load(w/'compiler.json');assert sha(native['path'])==native['sha256'];rows=[];seen=set()
while len(seen)<10:
 for receipt in sorted((w/'validated/progress').glob('*/result.json')):
  if receipt in seen:continue
  d=load(receipt);assert d['compiler_sha256']==compiler['sha256'];dram=d['settings']['memory'].startswith(('FCFS','FRFCFS'));candidate=receipt.parent/'candidate';source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
  for n,h in d['inputs'].items():assert sha(source.parent/n)==h
  for n,h in d['debug_snapshots'].items():assert sha(candidate/n)==h
  original=load(source.parent/'FireSim.anno.json');keys=[a['widgetConstructorKey'] for a in original if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];count=len(keys)
  def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
  phase='write-egress' if dram else 'host-memory-buffer';retained=load(candidate/f'post-fame-fased-{phase}-all.json');assert not (constructors(original)-constructors(retained))
  row={'name':d['name'],'models':count,'dram':dram,'receipt':str(receipt),'receipt_sha256':sha(receipt),'source_constructors_preserved':True,'returncode':d['returncode'],'stop':d['stderr_tail'][-1200:]}
  if dram:assert d['returncode']==1 and 'multiple FASED DRAM timing pipelines are unsupported' in d['stderr_tail']
  else:
   output=w/'production-probes'/receipt.parent.name;output.mkdir(parents=True,exist_ok=True);hostReport=output/'host.json';snapshot=candidate/'post-fame-fased-host-memory-buffer.mlir';command=[native['path'],'--check-production',str(snapshot),str(hostReport)]
   with (output/'host-check.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
   host=load(hostReport);assert host['passed'] and host['model_count']==count;row.update(host_report=str(hostReport),host_report_sha256=sha(hostReport),host_helper_replays=host['exact_helper_body_matches'])
   crossbar=candidate/'post-fame-host-memory-crossbar.mlir'
   if crossbar.exists():
    report=output/'crossbar.json';command=[native['path'],'--check-xbar-production',str(crossbar),str(report)]
    with (output/'crossbar-check.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
    actual=load(report);assert actual['passed'] and actual['models']==count and actual['source_leaf_checks']==37*count
    regions={}
    for i,key in enumerate(keys):
     name=key['memoryRegionName'];sets=key['axi4Edge']['address'];lo=min(s['base'] for s in sets);hi=max(s['base']|s['mask'] for s in sets);r=regions.setdefault(name,[lo,hi,[]]);r[0]=min(r[0],lo);r[1]=max(r[1],hi);r[2].append(i)
    ordered=[i for name,(lo,hi,indices) in sorted(regions.items(),key=lambda p:(p[1][1]-p[1][0]+1,p[0].encode('utf-16-be')),reverse=True) for i in indices]
    assert [r['model'] for r in actual['connection_order']]==ordered
    sizes=[1]+[1<<keys[i]['axi4Widths']['idBits'] for i in ordered];flights=[8]+[keys[i]['axi4Edge']['idReuse'] for i in ordered]
    for i,size in enumerate(sizes):
     start=sum(s for j,s in enumerate(sizes) if s>size or (s==size and j>i));assert actual['input_id_ranges'][i]=={'size':size,'start':start,'max_flight_per_id':flights[i]}
    for i,r in zip(ordered,actual['connection_order']):assert r['region']==keys[i]['memoryRegionName'] and r['id_bits']==keys[i]['axi4Widths']['idBits'] and r['max_flight_per_id']==keys[i]['axi4Edge']['idReuse']
    retainedCross=load(candidate/'post-fame-host-memory-crossbar-all.json');assert not (constructors(original)-constructors(retainedCross))
    row.update(through_crossbar=True,crossbar_report=str(report),crossbar_report_sha256=sha(report),crossbar_snapshot_sha256=sha(crossbar),crossbar_helper_replays=actual['exact_helper_body_matches'],crossbar_source_leaf_checks=actual['source_leaf_checks'],original_source_id_ranges_and_region_order_preserved=True)
   else:
    assert 'required host memory channel ID bits exceed the physical interface' in d['stderr_tail'],(d['name'],d['stderr_tail'])
    text=snapshot.read_text();m=re.search(r'goldengate.hostMemoryIDBits = (\d+) : i\d+',text);assert m
    assert math.ceil(math.log2(1+sum(1<<k['axi4Widths']['idBits'] for k in keys)))>int(m[1]);row.update(through_crossbar=False,source_physical_id_capacity_rejection_verified=True)
  seen.add(receipt);rows.append(row);print(row,flush=True)
 if len(seen)<10:time.sleep(2)
record={'passed':True,'compiler_sha256':compiler['sha256'],'native_builder_sha256':native['sha256'],'original_target_profile_probes':10,'actual_models':sum(r['models'] for r in rows),'latency_host_models':sum(r['models'] for r in rows if not r['dram']),'models_through_crossbar':sum(r['models'] for r in rows if r.get('through_crossbar')),'source_leaf_checks':sum(r.get('crossbar_source_leaf_checks',0) for r in rows),'exact_crossbar_helper_replays':sum(r.get('crossbar_helper_replays',0) for r in rows),'full_multiple_fased_supported':False,'rows':rows}
(w/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))
