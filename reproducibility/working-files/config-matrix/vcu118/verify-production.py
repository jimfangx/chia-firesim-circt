from pathlib import Path
import hashlib,json,re,sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'automation/config_matrix'))
import matrix

def module(sv,name):
 m=re.search(r'^module '+re.escape(name)+r'\b.*?^endmodule',sv,re.M|re.S)
 assert m,name
 return m[0]
def ports(body):
 result={};header=body[:body.index(');')]
 for m in re.finditer(r'\b(input|output|inout)\s+(?:\[(\d+):0\]\s*)?(.*?)(?=\b(?:input|output|inout)\b|$)',header,re.S):
  width=int(m[2])+1 if m[2] else 1
  for name in m[3].split(','):
   name=name.strip()
   if name:assert re.fullmatch(r'\w+',name),name;result[name]=(m[1],width)
 return result

def check(p):
 row=json.loads(p.read_text());input_dir=Path(row['input_dir'])
 for name,sha in row['inputs'].items():assert matrix.digest(input_dir/name)==sha
 a=json.loads((input_dir/'FireSim.anno.json').read_text());ctors=[x['widgetConstructorKey'] for x in a if x.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];assert len(ctors)==1;key=ctors[0];ranges=key['axi4Edge']['address'];low=min(x['base'] for x in ranges);high=max(x['base']|x['mask'] for x in ranges);allocated=((high-low+4096)//4096)*4096
 if row['status']!='compiled':
  assert allocated>4*(1<<30) and row['status']=='compile_failed' and 'VCU118 host memory allocation: LoadMem allocation exceeds physical host memory capacity' in row['stderr_tail'],(p,row['status'],row['stderr_tail'][-1000:])
  return {'receipt':str(p),'target':row['target'],'profile':row['profile'],'expected_physical_overcapacity':True,'allocated_bytes':allocated}
 assert 0<allocated<=4*(1<<30);connected=1 if allocated<=2*(1<<30) else 2;host_bits=30+connected;guest_bits=key['axi4Widths']['addrBits'];c=p.parent/'candidate';products,error=matrix.complete_files(c,'vcu118');assert not error and products==row['products'],(p,error);sv=(c/'FireSim-generated.sv').read_text();top=ports(module(sv,'F1Shim'))
 for i in [0,1]:
  for ch in ['aw','ar']:
   assert top[f'io_slave_{i}_{ch}_bits_addr']==('output',31)
   assert top[f'io_slave_{i}_{ch}_bits_id']==('output',6)
  assert top[f'io_slave_{i}_w_bits_data']==('output',64) and top[f'io_slave_{i}_r_bits_data']==('input',64)
 for ch in ['aw','ar']:
  assert top[f'io_pcis_{ch}_bits_addr']==('input',64) and top[f'io_pcis_{ch}_bits_id']==('input',4)
  assert top[f'io_master_{ch}_bits_addr']==('input',25) and top[f'io_master_{ch}_bits_id']==('input',12)
 assert top['io_pcis_w_bits_data']==('input',512) and top['io_pcis_r_bits_data']==('output',512)
 assert not any(n.startswith('io_qsfp') or n.startswith('io_pcim') or n.startswith('io_slave_2') for n in top)
 writer=ports(module(sv,'GGLoadMemWriter'));read=ports(module(sv,'GGLoadMemReadRequests'));translation=ports(module(sv,'GGFASEDAddressTranslation'));crossbar=ports(module(sv,'GGHostMemoryCrossbar'))
 for n in ['req_bits_addr','req_bits_len','mem_aw_bits_addr']:assert writer[n][1]==host_bits
 assert read['mem_ar_bits_addr'][1]==host_bits
 for ch in ['aw','ar']:
  assert translation[f'in_{ch}_bits_addr'][1]==guest_bits and translation[f'out_{ch}_bits_addr'][1]==host_bits
  assert crossbar[f'loadmem_{ch}_bits_addr'][1]==host_bits and crossbar[f'target_{ch}_bits_addr'][1]==host_bits
  for i in range(connected):assert crossbar[f'mem_{i}_{ch}_bits_addr'][1]==31 and crossbar[f'mem_{i}_{ch}_bits_id'][1]==6
 if connected==1:
  assert not any(n.startswith('mem_1_') for n in crossbar)
  for leaf in ['aw_valid','w_valid','ar_valid','b_ready','r_ready']:assert f"assign io_slave_1_{leaf} = 1'h0;" in module(sv,'F1Shim')
 for helper,register in [('GGLoadMemWriteMMIOBank','W_ADDRESS_H'),('GGLoadMemReadRequests','R_ADDRESS_H')]:assert not re.search(r'\breg\s+(?:\[[^\]]+\]\s*)?'+register+r'\b',module(sv,helper))
 arbiter=module(sv,'GGLoadMemRequestArbiter');assert f"assign out_bits_len = in_0_valid ? in_0_bits_len : {host_bits}'h{allocated//8:X};".lower() in arbiter.lower(),(p,'zero-fill length')
 h=(c/'FireSim-generated.const.h').read_text();vh=(c/'FireSim-generated.const.vh').read_text();d=(c/'FireSim-generated.defines.vh').read_text()
 assert '.mem = AXI4Config{6, 31, 64},' in h and '.mem_num_channels = 2,' in h
 assert 'MEM_HAS_CHANNEL0 1' in vh and 'MEM_HAS_CHANNEL1 1' in vh and 'MEM_ADDR_BITS 31' in vh and 'MEM_ID_BITS 6' in vh
 assert f'USE_DDR_CHANNEL_A {connected-1}' in d and 'USE_DDR_CHANNEL_B 0' in d and 'USE_DDR_CHANNEL_D 0' in d
 shim_annotations=json.loads((c/'post-fame-f1-shim-all.json').read_text())
 assert any(x.get('preLinkPath')=='partition/firesim_top' and x.get('postLinkPath')=='partition_wrapper/partition/firesim_top' for x in shim_annotations)
 assert 'partition_wrapper/partition/firesim_top/' in (c/'FireSim-generated.implementation.xdc').read_text()
 output_a=json.loads((c/'post-fame-host-memory-crossbar-all.json').read_text());clock_in=[x['widgetConstructorKey'] for x in a if x.get('widgetClass')=='midas.widgets.ClockBridgeModule'];clock_out=[x['widgetConstructorKey'] for x in output_a if x.get('widgetClass')=='midas.widgets.ClockBridgeModule'];assert clock_in and clock_in==clock_out
 has_cpu='.cpu_managed = std::nullopt' not in h
 assert has_cpu==bool(re.search(r'^module GGCPUStreamPortAdapter\b',sv,re.M))
 features={}
 if 'Instrumented' in row['target']:
  assert h.count('std::make_unique<synthesized_prints_t>')>0 and h.count('new synthesized_assertions_t(')>0 and '[CIRCT_FEATURE]' in h
  assert re.search(r'^module GGPrintBridgePayload\b',sv,re.M)
  csv=h.count('new autocounter_t(')
  if row['settings']['counter']=='WithAutoCounter':assert csv>0 and 'feature_domain0_cycles' in h
  else:assert row['settings']['counter']=='WithAutoCounterPrintf' and csv==0 and '[AutoCounter] feature_domain0_cycles:' in h
  features={'csv_widgets':csv,'prints_and_assertion_widgets':True,'scope':'RAM/threading/ILA flags selected; no claim of ILA probes on unannotated targets.'}
 return {'receipt':str(p),'target':row['target'],'profile':row['profile'],'allocated_bytes':allocated,'connected_channels':connected,'physical_channels':2,'aggregate_address_bits':host_bits,'physical_address_bits':31,'guest_address_bits':guest_bits,'physical_ids':6,'cpu_ids':4,'cpu_active':has_cpu,'preserved_clock_parameters':clock_in,'zero_fill_beats':allocated//8,'production_products':len(products),'features':features}

if __name__=='__main__':
 sha=sys.argv[1] if len(sys.argv)>1 else matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt');results=[]
 for folder in ['vcu118-native','vcu118-capacity','vcu118-instrumented']:
  for p in sorted((ROOT/'.local/config-matrix'/folder/'rows').glob('*/result.json')):
   r=json.loads(p.read_text())
   if r['compiler_sha256']==sha:results.append(check(p))
 result={'compiler_sha256':sha,'checked_rows':len(results),'compiled':sum(not r.get('expected_physical_overcapacity',False) for r in results),'expected_overcapacity_rejections':sum(r.get('expected_physical_overcapacity',False) for r in results),'rows':results}
 matrix.write_json(Path(sys.argv[2]) if len(sys.argv)>2 else ROOT/'.local/config-matrix/vcu118/production-verification.json',result);print(json.dumps({k:v for k,v in result.items() if k!='rows'}))
