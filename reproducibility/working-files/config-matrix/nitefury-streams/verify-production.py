from pathlib import Path
import collections,hashlib,json,re,subprocess,sys
base=Path('/scratch/jfx/fsim-circt');work=base/'.local/config-matrix/nitefury-streams';sys.path.insert(0,str(base/'sims/firesim/sim/goldengate-circt/test/Transforms'));from HostMemoryCrossbarRTLTest import module,ports
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();output=work/'production-verification.json';cache={r['receipt']:r for r in json.loads(output.read_text())['rows']} if output.exists() else {};rows=[];rejections=[]
paths=list((base/'.local/config-matrix/nitefury-native-slices/rows').glob('*/result.json'))
paths += [p for p in work.glob('nic[12]/*/result.json') if p.parent.name!='input']+list((work/'features-fixed').glob('WithAutoCounter*/result.json'))
for p in sorted(paths):
 d=json.loads(p.read_text());matrix='status' in d;source=Path(d['input_dir'] if 'input_dir' in d else d['source']['input']);src=json.loads((source/'FireSim.anno.json').read_text());fased=[a['widgetConstructorKey'] for a in src if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel']
 source_receipt=source/'result.json'
 recorded_source_hash=d.get('source_receipt_sha256',d.get('source',{}).get('source_receipt_sha256'))
 if recorded_source_hash and sha(source_receipt)!=recorded_source_hash:
  archived=source/'result.initial-assumption.json';assert archived.exists() and sha(archived)==recorded_source_hash
  source_receipt=archived
 source_metadata=json.loads(source_receipt.read_text());assert source_metadata['returncode']==0
 for name,h in source_metadata['products'].items():assert sha(source/name)==h,name
 if matrix:assert d['inputs']==source_metadata['products']
 source_snapshot={'receipt':str(source_receipt),'sha256':sha(source_receipt),'source_products_verified':True}
 if (d.get('status')=='compile_failed' if matrix else d['returncode']!=0):
  assert matrix and d['target']=='chipyard.MultiSimLLCChipletRocketConfig' and len(fased)==1,d
  address=fased[0]['axi4Edge']['address'];span=((max(a['base']|a['mask'] for a in address)-min(a['base'] for a in address)+1+4095)//4096)*4096
  assert span==4*(1<<30) and span>1<<30 and 'allocation exceeds physical host memory capacity' in d['stderr_tail']
  rejections.append({'receipt':str(p),'receipt_sha256':sha(p),'memory':d['settings']['memory'],'original_guest_allocation':span,'source_board_capacity':1<<30,'diagnostic':d['stderr_tail']});continue
 assert d.get('status','compiled')=='compiled';candidate=p.parent/'candidate'
 for name,h in d['products'].items():assert sha(candidate/name)==h,name
 if str(p) in cache:
  assert cache[str(p)]['receipt_sha256']==sha(p);cache[str(p)]['source_snapshot']=source_snapshot;rows.append(cache[str(p)]);continue
 extracted=json.loads((candidate/'post-bridge-extraction-all.json').read_text());constructors=lambda xs:collections.Counter(json.dumps((a['widgetClass'],a.get('widgetConstructorKey')),sort_keys=True) for a in xs if 'widgetClass' in a);assert not (constructors(src)-constructors(extracted))
 sv=(candidate/'FireSim-generated.sv').read_text();hdr=(candidate/'FireSim-generated.const.h').read_text();fields=ports(module(re.sub(r'//[^\n]*','',sv),'F1Shim'))
 expected={'io_master_aw_bits_addr':('input',25),'io_master_aw_bits_id':('input',12),'io_master_w_bits_data':('input',32),'io_pcis_aw_bits_addr':('input',64),'io_pcis_aw_bits_id':('input',4),'io_pcis_w_bits_data':('input',128),'io_pcis_w_bits_strb':('input',16),'io_pcis_r_bits_data':('output',128),'io_slave_0_aw_bits_addr':('output',30),'io_slave_0_aw_bits_id':('output',16),'io_slave_0_w_bits_data':('output',64)}
 for name,value in expected.items():assert fields[name]==value,(name,fields[name])
 assert not any(name.startswith(('io_qsfp','io_pcim')) for name in fields)
 assert '.ctrl = AXI4Config{12, 25, 32}' in hdr and '.mem = AXI4Config{16, 30, 64}' in hdr
 hasCPU='module GGCPUStreamRead(' in sv
 assert ('.cpu_managed = AXI4Config{4, 64, 128}' in hdr)==hasCPU
 origins=json.loads((candidate/'FireSim-generated.memory-origins.json').read_text());binding=origins['binding'];assert hashlib.sha256((candidate/'FireSim-generated.sv').read_bytes()[:binding['bytes']]).hexdigest()==binding['sha256']
 if fased:
  assert len(fased)==1 and '.mem_num_channels = 1,' in hdr
  key=fased[0];e=key['axi4Edge'];a=key['axi4Widths'];profile=d['settings']['memory'] if matrix else d['profile'];capacity=32 if profile=='LBP32R32W' or 'FRFCFS' in profile else 16;effective=min(capacity,e['maxFlight']);virtual=e['idReuse']*(1<<a['idBits'])*e['maxReadTransfer']*a['dataBits'];physical=effective*e['maxReadTransfer']*a['dataBits'];translated=virtual>0x20000 and virtual>physical+0x10000;entries=1<<((e['maxReadTransfer']*(1 if translated else e['idReuse'])-1).bit_length());queues=effective if translated else 1<<a['idBits'];assert len(origins['memories'])==1
  m=origins['memories'][0];assert m['source']['depth']==queues*entries and m['source']['width']==a['dataBits']+1
 else:
  assert not origins['memories'] and '.mem_num_channels = 0,' in hdr and 'new loadmem_t' not in hdr and 'module GGFASEDTokenEngine' not in sv
 if 'features-fixed' in str(p):
  assert '[CIRCT_FEATURE]' in hdr and 'new synthesized_assertions_t' in hdr
  assert all(name in hdr for name in ['feature_domain0_active','feature_domain0_cycles','feature_domain0_wrap'])
  if p.parent.name=='WithAutoCounter':assert 'new autocounter_t' in hdr and 'module GGAutoCounter' in sv
  else:assert '[AutoCounter] feature_domain0_' in hdr
 if 'nic1' in str(p) or 'nic2' in str(p):
  count=d['source']['count'];assert sum('SimpleNICBridge' in a.get('widgetClass','') for a in src)==count
  assert hdr.count('new simplenic_t(')==count
  assert 'module GGCPUStreamWrite(' in sv
 cmd=['c++','-std=c++20','-fsyntax-only']+['-I'+str(base/x) for x in ['sims/firesim/sim/midas/src/main/cc','generators/firechip/bridgestubs/src/main/cc','.conda-env/riscv-tools/include','.conda-env/include']]+['-I'+str(candidate),str(base/'.local/config-matrix/lbp32/header-probe.cc')]
 r=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=90);assert r.returncode==0,r.stdout
 rows.append({'receipt':str(p),'receipt_sha256':sha(p),'compiler_sha256':d['compiler_sha256'],'target':d['target'] if matrix else d.get('configs',d.get('source',{}).get('configs')),'profile':d['settings']['memory'] if matrix else d['profile'],'input_bridge_constructors_and_clocks_retained':True,'source_platform_geometry_verified':True,'native_memory_origin_bound_to_sv':True,'actual_cpp_header_valid':True,'header_command':cmd,'source_snapshot':source_snapshot});print(p.parent.name,'verified',flush=True)
output.write_text(json.dumps({'passed':True,'verified_rows':len(rows),'expected_capacity_rejections':rejections,'selected_runs_complete':len(rows)==30 and len(rejections)==6,'full_matrix_complete':False,'rows':rows},indent=2)+'\n')
