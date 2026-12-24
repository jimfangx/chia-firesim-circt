from pathlib import Path
import collections,hashlib,importlib.util,json,subprocess,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-headers';test=root/'sims/firesim/sim/goldengate-circt/test/Support/MultiFASEDHeaderTest.py';spec=importlib.util.spec_from_file_location('abi',test);abi=importlib.util.module_from_spec(spec);spec.loader.exec_module(abi)
def load(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
compiler=load(w/'compiler.json');assert sha(compiler['path'])==compiler['sha256'];rows=[];seen=set()
while len(seen)<10:
 for receipt in sorted((w/'validated/progress').glob('*/result.json')):
  if receipt in seen:continue
  d=load(receipt);assert d['compiler_sha256']==compiler['sha256'];source=Path(d['source_receipt']);assert sha(source)==d['source_receipt_sha256']
  for n,h in d['inputs'].items():assert sha(source.parent/n)==h
  original=load(source.parent/'FireSim.anno.json');keys=[r['widgetConstructorKey'] for r in original if r.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];dram=d['settings']['memory'].startswith(('FCFS','FRFCFS'));row={'name':d['name'],'dram':dram,'models':len(keys),'receipt':str(receipt),'receipt_sha256':sha(receipt)}
  if dram:
   assert d['returncode']==1 and 'multiple FASED DRAM timing pipelines are unsupported' in d['stderr_tail'];row['endpoint']='independent_ddr_timing'
  else:
   assert d['returncode']==0,(d['name'],d['stderr_tail']);candidate=receipt.parent/'candidate';ref=Path(d['reference_receipt']);assert sha(ref)==d['reference_receipt_sha256'];before=load(ref);snapshot=candidate/'post-fame-fpga-top.mlir';old=ref.parent/'candidate/post-fame-fpga-top.mlir';assert sha(snapshot)==sha(old),'header work changed pre-header hardware snapshot'
   def ctors(xs):return collections.Counter(json.dumps((r['widgetClass'],r.get('widgetConstructorKey')),sort_keys=True) for r in xs if 'widgetClass' in r)
   retained=load(candidate/'post-fame-fpga-top-all.json');assert not(ctors(original)-ctors(retained))
   for n,h in d['products'].items():assert sha(candidate/n)==h
   out=w/'production-abi'/receipt.parent.name;report=abi.check_header(candidate/'FireSim-generated.const.h',snapshot,source.parent/'FireSim.anno.json',out,'/usr/bin/c++');assert report['passed'] and report['models']==len(keys)
   fragments=(out/'fased-only.const.h').read_bytes();reference=w/'snapshots'/receipt.parent.name/'abi/fased-only.const.h'
   while not reference.exists():time.sleep(2)
   assert reference.read_bytes()==fragments,'full compiler header differs from independently tested source snapshot header'
   row.update(endpoint='complete_compile',products=len(d['products']),source_bridge_and_clock_constructors_preserved=True,pre_header_ir_byte_identical_to_crossbar_epoch=True,pre_header_ir_sha256=sha(snapshot),abi_report=str(out/'verification.json'),abi_report_sha256=sha(out/'verification.json'),read_entries=report['read_address_entries'],write_entries=report['write_address_entries'])
  seen.add(receipt);rows.append(row);print(row,flush=True)
 if len(seen)<10:time.sleep(2)
assert len(rows)==10 and sum(r['models'] for r in rows)==32
successful=[r for r in rows if not r['dram']];assert len(successful)==5 and sum(r['models'] for r in successful)==16
record={'passed':True,'compiler_sha256':compiler['sha256'],'original_target_profile_cases':10,'actual_models':32,'complete_original_multiple_model_compiles':5,'complete_original_latency_models':16,'compiled_read_address_entries':sum(r['read_entries'] for r in successful),'compiled_write_address_entries':sum(r['write_entries'] for r in successful),'pre_header_hardware_ir_byte_identical_cases':5,'expected_multiple_ddr_timing_rejections':5,'full_matrix_complete':False,'full_multiple_fased_supported':False,'scope':'Five original LatencyPipe configurations now complete the native compiler and emit simulator RTL and all model constructors. All pre-header FPGA hardware IR is byte identical to the previously source-validated crossbar epoch; source bridge/clock constructors are preserved. Generated driver fragments compile and execute in a recording registry and match independently checked full snapshots. Five original DDR cases retain the timing guard. No FPGA execution or original TL width-chain equivalence is claimed.','rows':rows}
(w/'production-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))
