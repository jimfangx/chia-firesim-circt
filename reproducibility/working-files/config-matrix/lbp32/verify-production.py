from pathlib import Path
import collections,hashlib,json,re,subprocess
base=Path('/scratch/jfx/fsim-circt');work=base/'.local/config-matrix/lbp32'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
probe=work/'header-probe.cc';probe.write_text((base/'.local/config-matrix/no-dram/header-probe.cc').read_text().replace('static_assert(conf_target.mem_num_channels == 0);',''))
previous=work/'production-verification.json'
cache={r['receipt']:r for r in json.loads(previous.read_text())['rows']} if previous.exists() else {}
rows=[];expected_rejections=[]
for scope in ['lbp32-native','lbp32-ddr-regressions','lbp32-instrumented','lbp32-no-dram']:
 for p in sorted((base/'.local/config-matrix'/scope/'rows').glob('*/result.json')):
  d=json.loads(p.read_text());source=json.loads((Path(d['input_dir'])/'FireSim.anno.json').read_text())
  fased=[a['widgetConstructorKey'] for a in source if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel']
  if d['status']!='compiled':
   assert scope=='lbp32-instrumented' and d['platform']=='corigin' and d['status']=='compile_failed' and 'allocation exceeds physical host memory capacity' in d['stderr_tail'],str(p)
   assert len(fased)==1;addresses=fased[0]['axi4Edge']['address'];start=min(a['base'] for a in addresses);bound=max(a['base']|a['mask'] for a in addresses);span=((bound-start+1+4095)//4096)*4096
   assert span==16*(1<<30) and span>8*(1<<30)
   expected_rejections.append({'receipt':str(p),'receipt_sha256':sha(p),'preserved_guest_allocation':span,'upstream_board_capacity':8*(1<<30),'expected_capacity_diagnostic':d['stderr_tail']});continue
  candidate=p.parent/'candidate'
  for name,h in d['products'].items():assert sha(candidate/name)==h,name
  if str(p) in cache:
   assert cache[str(p)]['receipt_sha256']==sha(p)
   rows.append(cache[str(p)]);continue
  extracted=json.loads((candidate/'post-bridge-extraction-all.json').read_text())
  def constructors(xs):return collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a)
  assert not (constructors(source)-constructors(extracted)),str(p)
  sv=(candidate/'FireSim-generated.sv').read_text();hdr=(candidate/'FireSim-generated.const.h').read_text();origins=json.loads((candidate/'FireSim-generated.memory-origins.json').read_text());binding=origins['binding']
  assert hashlib.sha256((candidate/'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest()==binding['sha256']
  if scope=='lbp32-no-dram':
   assert not fased and '.mem_num_channels = 0,' in hdr and not origins['memories']
   assert 'new loadmem_t' not in hdr and 'module GGFASEDTokenEngine' not in sv
  else:
   assert len(fased)==1;key=fased[0];e=key['axi4Edge'];a=key['axi4Widths'];memory=d['settings']['memory'];capacity=32 if memory=='LBP32R32W' or 'FRFCFS' in memory else 16;effective=min(capacity,e['maxFlight'])
   virtual=e['idReuse']*16*e['maxReadTransfer']*a['dataBits'];physical=effective*e['maxReadTransfer']*a['dataBits'];translated=virtual>0x20000 and virtual>physical+0x10000
   entries=1<<((e['maxReadTransfer']*(1 if translated else e['idReuse'])-1).bit_length());queues=effective if translated else 16
   assert len(origins['memories'])==1
   m=origins['memories'][0];assert m['source']['depth']==queues*entries and m['source']['width']==a['dataBits']+1
   if memory in ['', 'LBP32R32W']:
    bank=re.search(r'^module GGFASEDRequestLimits\b.*?^endmodule',sv,re.M|re.S)[0]
    for name in ['writeMaxReqs','readMaxReqs']:assert re.search(name+r" <= 32'h0*"+format(effective,'x')+r';',bank,re.I),str(p)
    assert 'module GGFASEDFRFCFSMMIO' not in sv
  if scope=='lbp32-instrumented':
   assert '[CIRCT_FEATURE]' in hdr and 'new synthesized_assertions_t' in hdr
   assert all(label in hdr for label in ['feature_domain0_active','feature_domain0_cycles','feature_domain0_wrap'])
   if d['settings']['counter']=='WithAutoCounter':assert 'new autocounter_t' in hdr and 'module GGAutoCounter' in sv
   else:assert '[AutoCounter] feature_domain0_' in hdr
  cmd=['c++','-std=c++20','-fsyntax-only']+['-I'+str(base/p) for p in ['sims/firesim/sim/midas/src/main/cc','generators/firechip/bridgestubs/src/main/cc','.conda-env/riscv-tools/include','.conda-env/include']]+['-I'+str(candidate),str(probe)]
  r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90);assert r.returncode==0,r.stdout
  rows.append({'receipt':str(p),'receipt_sha256':sha(p),'scope':scope,'target':d['target'],'platform':d['platform'],'settings':d['settings'],'compiler_sha256':d['compiler_sha256'],'input_bridge_constructors_and_clocks_retained':True,'native_memory_origin_bound_to_sv':True,'actual_cpp_headers_checked':True,'header_command':cmd})
  print(scope,d['target'],d['platform'],d['settings']['memory'] or 'default','verified',flush=True)
counts=dict(collections.Counter(r['scope'] for r in rows));complete=counts=={'lbp32-native':32,'lbp32-ddr-regressions':6,'lbp32-instrumented':6,'lbp32-no-dram':24} and len(expected_rejections)==2
(work/'production-verification.json').write_text(json.dumps({'verified_rows':len(rows),'counts':counts,'expected_capacity_rejections':expected_rejections,'selected_runs_complete':complete,'full_matrix_complete':False,'rows':rows},indent=2)+'\n')
