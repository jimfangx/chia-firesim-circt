from pathlib import Path
import json,hashlib,re,subprocess,concurrent.futures,sys
root=Path.cwd();base=root/'.local/config-matrix';out=base/'no-dram';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
physical={'u200':(1,34,16,16),'u250':(1,34,16,16),'u280':(1,34,16,16),'vcu118':(2,31,6,4),'f2':(1,34,16,16),'f1':(4,34,16,16),'corigin':(1,33,16,16),'v80':(1,35,16,6)}
probe=out/'header-probe.cc';jobs=[]
for name in sys.argv[1:] or ['no-dram-native','no-dram-additional','no-dram-empty','no-dram-features','no-dram-instrumented']:
 for p in (base/name/'rows').glob('*/result.json'):
  j=json.loads(p.read_text())
  if j['status']=='compiled':jobs.append((p,j))
def verify(item):
 p,j=item;d=p.parent/'candidate';inputs=Path(j['input_dir']);a=json.loads((inputs/'FireSim.anno.json').read_text());b=json.loads((d/'post-fame-f1-shim-all.json').read_text())
 for f,h in j['inputs'].items():assert sha(inputs/f)==h,(p,f)
 for f,h in j['products'].items():assert sha(d/f)==h,(p,f)
 constructors=lambda xs:[(x.get('widgetClass'),x.get('widgetConstructorKey')) for x in xs if x.get('widgetClass')]
 expected=constructors(a);original_classes={cls for cls,key in expected};assert expected==[(cls,key) for cls,key in constructors(b) if cls in original_classes],(p,'constructor preservation')
 assert not any(x.get('widgetClass')=='midas.models.FASEDMemoryTimingModel' for x in a)
 sv=(d/'FireSim-generated.sv').read_text();h=(d/'FireSim-generated.const.h').read_text();assert '.mem_num_channels = 0,' in h
 assert not re.search(r'(?m)^module GG(?:FASED|LoadMem)',sv)
 assert 'new loadmem_t(' not in h and 'registry.get_widget<loadmem_t>()' not in h and 'new FASEDMemoryTimingModel(' not in h
 ports=re.search(r'(?ms)^module FPGATop\b.*?\);',sv)[0];assert not re.search(r'\bmem_\d+_',ports)
 channels,bits,ids,cpu=physical[j['platform']]
 assert f'.mem = AXI4Config{{{ids}, {bits}, 64}}' in h
 for i in range(channels):
  for ch,leaf in [('aw','valid'),('w','valid'),('ar','valid'),('b','ready'),('r','ready')]:
   assert re.search(r'assign io_slave_'+str(i)+'_'+ch+'_'+leaf+r"\s*=\s*1'h0;",sv),(p,i,ch)
 tsi=any(x.get('widgetClass')=='firechip.goldengateimplementations.TSIBridgeModule' for x in a)
 if tsi:assert 'new tsibridge_t(' in h and 'args,\n  false,\n  0ULL' in h
 header_out=out/'header-probes'/p.parent.parent.parent.name;header_out.mkdir(parents=True,exist_ok=True)
 command=['c++','-std=c++20','-fsyntax-only','-I'+str(root/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(root/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(root/'.conda-env/riscv-tools/include'),'-I'+str(root/'.conda-env/include'),'-I'+str(d),str(probe)]
 log=header_out/(j['row_id']+'.log')
 with log.open('w') as f:result=subprocess.run(command,stdout=f,stderr=subprocess.STDOUT,timeout=90)
 assert result.returncode==0,(p,log.read_text()[-2000:])
 return {'receipt':str(p),'receipt_sha256':sha(p),'compiler_sha256':j['compiler_sha256'],'target':j['target'],'platform':j['platform'],'profile':j['profile'],'constructors_and_clocks_preserved':True,'logical_memory_channels':0,'physical_memory_channels':channels,'all_physical_memory_handshakes_inactive':True,'tsi_uses_serial_without_loadmem':tsi,'real_cpp_headers_checked':True,'header_command':command,'header_probe_sha256':sha(probe)}
def main():
 with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:rows=list(pool.map(verify,jobs))
 result={'verified_rows':len(rows),'rows':rows};(out/'production-verification.json').write_text(json.dumps(result,indent=2)+'\n');print('No-DRAM hardware, constructors, clocks and real C++ headers verified:',len(rows))

if __name__ == '__main__':main()
