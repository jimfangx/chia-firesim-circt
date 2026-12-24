from pathlib import Path
import hashlib,json,os,re,shutil,subprocess,sys

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/test/Transforms'))
from FCFSLLCProgrammingRTLTest import testbench
from HostMemoryCrossbarRTLTest import module,ports
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert json.loads((out/'build-result.json').read_text())['returncode']==0
source_manifest=out.parent/'latency-pipe-llc-gap/rtl-reference-v2/generation.json'
manifest=json.loads(source_manifest.read_text());assert manifest['complete']
assert all(digest(p)==h for p,h in manifest['source_sha256'].items())
tool=root/'.conda-env/bin/verilator';firtool=root/'.conda-env/riscv-tools/bin/firtool'
binary=out/('mmio-test-'+digest(root/'.local/goldengate-circt-tests/goldengate-fased-frfcfs-mmio-test'))
if not binary.exists():shutil.copy2(root/'.local/goldengate-circt-tests/goldengate-fased-frfcfs-mmio-test',binary)
env=dict(os.environ);env['PATH']=str(tool.parent)+':'+env.get('PATH','')
production=Path(sys.argv[1]).resolve()if len(sys.argv)>1 else None
model_index=int(sys.argv[2])if len(sys.argv)>2 else 0
production_flight=int(sys.argv[3])if len(sys.argv)>3 else 32
record={'passed':False,'cases':[],'source_receipt_sha256':digest(source_manifest),
 'scope':'Original Widget+MCRFile versus native programming bank. Production mode also connects the emitted native MCRFile to the bank and compares public AXI transport independently.',
 'production_sv_sha256':digest(production)if production else None,'full_matrix_complete':False}
suite=out/(('programming-production'+('-'+str(model_index)if model_index else''))if production else'programming-components');suite.mkdir(exist_ok=False)
for flight in ([production_flight]if production else[10,32]):
 folder=suite/f'p{flight}';folder.mkdir()
 source_dir=source_manifest.parent/f'programming-a32-p{flight}-llc1'
 if model_index:
  assert production and model_index==1 and flight==20
  source_dir=out/'rocc-programming20'
  extra=json.loads((source_dir/'generation.json').read_text())
  assert extra['returncode']==0 and all(digest(source_dir/n)==h for n,h in extra['products'].items())
 source=source_dir/'LatencyPipeLLCProgrammingWidget.v';source_schema=json.loads((source_dir/'catalogue.json').read_text())
 native_schema=folder/'native-catalogue.json';commands=[]
 def run(cmd,name):
  commands.append(list(map(str,cmd)))
  with (folder/(name+'.log')).open('w')as log:r=subprocess.run(commands[-1],cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
  assert r.returncode==0,(folder/(name+'.log')).read_text()[-5000:]
 run([binary,'--catalogue',native_schema,'latency-pipe-llc','34','1',str(flight)],'catalogue')
 rows=json.loads(native_schema.read_text());assert len(rows)==len(source_schema)==29
 for a,b in zip(source_schema,rows):
  assert a['name']==b['name']and a['offset']==4*b['index']
  assert a['properties']['width']==b['width']and a['properties']['writeable']==b['writeable']and int(a['properties']['initial'])==b['initial']
 sv=folder/'native.sv'
 if production:
  text=production.read_text();suffix='_'+str(model_index)if model_index else''
  body=module(text,'GGFASEDFRFCFSMMIO'+suffix)+'\n'+module(text,'GGFASEDMCRFile'+suffix)+'\n'
  if suffix:
   for name in ['GGFASEDFRFCFSMMIO','GGFASEDMCRFile']:body=re.sub(r'\b'+name+suffix+r'\b',name,body)
  sv.write_text('`ifndef PRINTF_COND_\n`define PRINTF_COND_ 1\n`endif\n'+body)
 else:
  fixture=folder/'native.mlir';run([binary,'--fixture',fixture,'latency-pipe-llc','34','1',str(flight)],'fixture')
  run([firtool,fixture,'--format=mlir','--disable-all-randomization','--strip-debug-info','-o',sv],'lower')
 tb_text=testbench(source.read_text(),sv.read_text(),rows,source_name='LatencyPipeLLCProgrammingWidget',exact_coverage=True)
 if production:
  definitions=[];bindings=[];checks=[]
  nports=ports(module(re.sub(r'//[^\n]*','',sv.read_text()),'GGFASEDMCRFile'))
  sports=ports(module(re.sub(r'//[^\n]*','',source.read_text()),'LatencyPipeLLCProgrammingWidget'))
  for name,(direction,width)in nports.items():
   if name in ['clock','reset']:expr=name
   elif name.startswith('nasti_'):
    original='io_ctrl_'+name[len('nasti_'):]
    if direction=='input':expr=original
    else:
     expr='transport_'+name;definitions.append(f'wire [{width-1}:0] {expr};')
     assert sports[original][0]=='output'
     guard="1'b1"
     if name.startswith('nasti_r_bits_'):guard='io_ctrl_r_valid'
     if name.startswith('nasti_b_bits_'):guard='io_ctrl_b_valid'
     checks.append(f'if(({guard}) && {expr} !== {original})$fatal(1,"native AXI transport differs: {name}");')
   else:
    assert name.startswith('mcr_')
    expr=('n_'+name)if direction=='input'else('transport_'+name)
    if direction=='output':definitions.append(f'wire [{width-1}:0] {expr};')
   bindings.append(f'.{name}({expr})')
  for i in range(29):
   for field in ['valid','bits']:
    old=f'.mcr_write_{i}_{field}(sourceDUT.crFile_io_mcr_write_{i}_{field})'
    # The existing bank test ties read-only writes low; connect native decoder
    # output here too. Stimulus writes only writable words.
    if not rows[i]['writeable']:old=f".mcr_write_{i}_{field}('0)"
    assert tb_text.count(old)==1,old
    tb_text=tb_text.replace(old,f'.mcr_write_{i}_{field}(transport_mcr_write_{i}_{field})')
   old=f'.mcr_read_{i}_ready(io_ctrl_r_ready)';assert tb_text.count(old)==1
   tb_text=tb_text.replace(old,f'.mcr_read_{i}_ready(transport_mcr_read_{i}_ready)')
  old='.mcr_wstrb(io_ctrl_w_bits_strb)';assert tb_text.count(old)==1
  tb_text=tb_text.replace(old,'.mcr_wstrb(transport_mcr_wstrb)')
  tb_text=tb_text.replace('module tb;','module tb;\n'+'\n'.join(definitions)+'\nGGFASEDMCRFile nativeTransport('+','.join(bindings)+');',1)
  old='task automatic tick(); #1;if(cycles>0)begin';assert tb_text.count(old)==1
  tb_text=tb_text.replace(old,old+'\n'+'\n'.join(checks),1)
 tb=folder/'tb.sv';tb.write_text(tb_text)
 run([tool,'--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',folder/'obj',source,sv,tb],'build')
 run([folder/'obj/Vtb'],'run')
 result=(folder/'run.log').read_text();coverage=json.loads(re.search(r'^\{.*\}$',result,re.M)[0])
 record['cases'].append({'capacity':flight,'commands':commands,'coverage':coverage,
  'public_axi_transport_compared':bool(production),'native_catalogue_matches_source':True,
  'input_sha256':{str(p):digest(p)for p in[source,source_dir/'catalogue.json',binary,sv,tb]}})
 (suite/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('LatencyPipe+LLC programming',flight,coverage,'production transport'if production else'component bank',flush=True)
record['passed']=True;(suite/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
