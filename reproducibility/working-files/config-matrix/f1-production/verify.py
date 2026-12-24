from pathlib import Path
import importlib.util,json,re,sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
spec=importlib.util.spec_from_file_location('vcu_verifier',ROOT/'.local/config-matrix/vcu118/verify-production.py');vcu=importlib.util.module_from_spec(spec);spec.loader.exec_module(vcu);module,ports=vcu.module,vcu.ports

def check(p):
 r=json.loads(p.read_text());inputs=Path(r['input_dir'])
 for name,h in r['inputs'].items():assert matrix.digest(inputs/name)==h
 a=json.loads((inputs/'FireSim.anno.json').read_text());keys=[x['widgetConstructorKey'] for x in a if x.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];assert len(keys)==1;key=keys[0];ranges=key['axi4Edge']['address'];lo=min(x['base'] for x in ranges);hi=max(x['base']|x['mask'] for x in ranges);allocated=((hi-lo+4096)//4096)*4096
 if r['status']!='compiled':
  assert allocated>(1<<36) and r['status']=='compile_failed' and 'F1 host memory allocation: LoadMem allocation exceeds physical host memory capacity' in r['stderr_tail'],(p,r['status'],r['stderr_tail'][-1000:])
  return {'receipt':str(p),'target':r['target'],'profile':r['profile'],'expected_overcapacity':True,'allocated_bytes':allocated}
 assert 0<allocated<=1<<36;connected=(allocated-1)//(1<<34)+1;host=34+(connected-1).bit_length();guest=key['axi4Widths']['addrBits'];c=p.parent/'candidate';products,error=matrix.complete_files(c,'f1');assert not error and products==r['products'],(p,error);sv=(c/'FireSim-generated.sv').read_text();body=module(sv,'F1Shim');top=ports(body)
 for i in range(4):
  for ch in ['aw','ar']:assert top[f'io_slave_{i}_{ch}_bits_addr']==('output',34) and top[f'io_slave_{i}_{ch}_bits_id']==('output',16)
  assert top[f'io_slave_{i}_w_bits_data']==('output',64) and top[f'io_slave_{i}_r_bits_data']==('input',64)
  if i>=connected:
   for leaf in ['aw_valid','w_valid','ar_valid','b_ready','r_ready']:assert f"assign io_slave_{i}_{leaf} = 1'h0;" in body
 for ch in ['aw','ar']:
  assert top[f'io_pcis_{ch}_bits_addr']==('input',64) and top[f'io_pcis_{ch}_bits_id']==('input',16)
  assert top[f'io_master_{ch}_bits_addr']==('input',25) and top[f'io_master_{ch}_bits_id']==('input',12)
  assert top[f'io_pcim_{ch}_bits_addr']==('output',64) and top[f'io_pcim_{ch}_bits_id']==('output',6)
 assert top['io_pcis_w_bits_data']==('input',512) and top['io_pcis_r_bits_data']==('output',512)
 assert top['io_pcim_w_bits_data']==('output',512) and top['io_pcim_r_bits_data']==('input',512)
 for ch,direction in [('w','output'),('b','input'),('r','input')]:assert top[f'io_pcim_{ch}_bits_id']==(direction,6)
 for leaf in ['aw_valid','w_valid','ar_valid','b_ready','r_ready']:assert f"assign io_pcim_{leaf} = 1'h0;" in body
 assert not any(n.startswith('io_qsfp') or n.startswith('io_slave_4') for n in top)
 writer=ports(module(sv,'GGLoadMemWriter'));read=ports(module(sv,'GGLoadMemReadRequests'));translation=ports(module(sv,'GGFASEDAddressTranslation'));xbar=ports(module(sv,'GGHostMemoryCrossbar'))
 for n in ['req_bits_addr','req_bits_len','mem_aw_bits_addr']:assert writer[n][1]==host
 assert read['mem_ar_bits_addr'][1]==host
 for ch in ['aw','ar']:
  assert translation[f'in_{ch}_bits_addr'][1]==guest and translation[f'out_{ch}_bits_addr'][1]==host
  assert xbar[f'loadmem_{ch}_bits_addr'][1]==host and xbar[f'target_{ch}_bits_addr'][1]==host
  for i in range(connected):assert xbar[f'mem_{i}_{ch}_bits_addr'][1]==34 and xbar[f'mem_{i}_{ch}_bits_id'][1]==16
 if connected<4:assert not any(n.startswith(f'mem_{connected}_') for n in xbar)
 for helper,register in [('GGLoadMemWriteMMIOBank','W_ADDRESS_H'),('GGLoadMemReadRequests','R_ADDRESS_H')]:
  m=re.search(r'\breg\s+\[(\d+):0\]\s*'+register+r'\s*;',module(sv,helper));assert m and int(m[1])+1==host-32,(p,register,host)
 assert f"assign out_bits_len = in_0_valid ? in_0_bits_len : {host}'h{allocated//8:X};".lower() in module(sv,'GGLoadMemRequestArbiter').lower()
 h=(c/'FireSim-generated.const.h').read_text();vh=(c/'FireSim-generated.const.vh').read_text();d=(c/'FireSim-generated.defines.vh').read_text();assert '.mem = AXI4Config{16, 34, 64}' in h and '.mem_num_channels = 4' in h and '.ctrl = AXI4Config{12, 25, 32}' in h and '.qsfp = FPGATopQSFPConfig{256, 0}' in h and '.fpga_managed = std::nullopt' in h
 for i in range(4):assert f'MEM_HAS_CHANNEL{i} 1' in vh
 assert 'MEM_ADDR_BITS 34' in vh and 'MEM_ID_BITS 16' in vh and 'QSFP_HAS_CHANNEL' not in vh and 'FPGA_MANAGED_AXI4_PRESENT' not in vh
 for i,name in [(1,'A'),(2,'B'),(3,'D')]:assert f'USE_DDR_CHANNEL_{name} {int(i<connected)}' in d
 raw=json.loads((c/'post-fame-f1-shim-all.json').read_text());assert any(x.get('preLinkPath')=='firesim_top' and x.get('postLinkPath')=='WRAPPER_INST/CL/firesim_top' for x in raw)
 assert 'WRAPPER_INST/CL/firesim_top/' in (c/'FireSim-generated.implementation.xdc').read_text()
 output=json.loads((c/'post-fame-host-memory-crossbar-all.json').read_text());clock_in=[x['widgetConstructorKey'] for x in a if x.get('widgetClass')=='midas.widgets.ClockBridgeModule'];clock_out=[x['widgetConstructorKey'] for x in output if x.get('widgetClass')=='midas.widgets.ClockBridgeModule'];assert clock_in and clock_in==clock_out
 cpu='.cpu_managed = std::nullopt' not in h;assert cpu==bool(re.search(r'^module GGCPUStreamPortAdapter\b',sv,re.M))
 if cpu:assert '.cpu_managed = AXI4Config{16, 64, 512}' in h
 feature={}
 if 'Instrumented' in r['target']:
  assert h.count('std::make_unique<synthesized_prints_t>')>0 and h.count('new synthesized_assertions_t(')>0 and '[CIRCT_FEATURE]' in h and re.search(r'^module GGPrintBridgePayload\b',sv,re.M)
  csv=h.count('new autocounter_t(')
  if r['settings']['counter']=='WithAutoCounter':assert csv>0 and 'feature_domain0_cycles' in h
  else:assert r['settings']['counter']=='WithAutoCounterPrintf' and csv==0 and '[AutoCounter] feature_domain0_cycles:' in h
  feature={'actual_csv_widgets':csv,'actual_print_and_assert_widgets':True,'scope':'RAM/threading/ILA flags are selected; no claim of ILA probes on unannotated targets.'}
 return {'receipt':str(p),'target':r['target'],'profile':r['profile'],'allocated_bytes':allocated,'connected_channels':connected,'physical_channels':4,'source_address_bits':host,'physical_address_bits':34,'guest_address_bits':guest,'physical_pcim':True,'cpu_active':cpu,'clock_parameters':clock_in,'zero_fill_beats':allocated//8,'fased_flight':key['axi4Edge']['idReuse'],'features':feature,'products':len(products)}

if __name__=='__main__':
 sha=matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt');results=[]
 for folder in ['f1-native','f1-capacity','f1-instrumented']:
  for p in sorted((ROOT/'.local/config-matrix'/folder/'rows').glob('*/result.json')):
   r=json.loads(p.read_text())
   if r['compiler_sha256']==sha:results.append(check(p))
 result={'compiler_sha256':sha,'compiled':sum(not x.get('expected_overcapacity') for x in results),'expected_overcapacity':sum(bool(x.get('expected_overcapacity')) for x in results),'rows':results};matrix.write_json(ROOT/'.local/config-matrix/f1-production/production-verification.json',result);print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
