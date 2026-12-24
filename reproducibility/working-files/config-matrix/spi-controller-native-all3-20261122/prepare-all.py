from pathlib import Path
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
probe=root/'.local/config-matrix/spi-controller-native-v2-20261122'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((probe/'emitter-build.json').read_text());assert build['status']=='passed'
assert D(probe/'emit-controller')==build['emitter_sha256']
record={'status':'running','cases':[],'input_sha256':{str(p):D(p) for p in [Path(__file__),out/'prepare.py',out/'wrap.py',probe/'emit-controller',probe/'emitter-build.json']},'all_invocations_finished':False,'full_matrix_complete':False}
for name,target in [('large-rom','LargeSPIFlashROMRocketConfig'),('small-rw','SmallSPIFlashRocketConfig'),('many-peripherals','ManyPeripheralsRocketConfig')]:
 c=out/name
 commands=[['python3',str(out/'prepare.py'),'--target',target,'--output',str(c)],
  [str(probe/'emit-controller'),str(c/'controller.fir'),str(c/'controller.anno.json'),str(c/'native.sv')],
  [str(root/'.conda-env/riscv-tools/bin/firtool'),'--format=fir','--verilog','--disable-all-randomization',str(c/'controller.fir'),'-o',str(c/'reference.sv')],
  ['python3',str(out/'wrap.py'),'--case',str(c)]]
 entry={'name':name,'commands':commands,'steps':[]};record['cases'].append(entry)
 for i,cmd in enumerate(commands):
  with (out/(name+'-'+str(i)+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
  entry['steps'].append({'returncode':r.returncode})
  (out/'emit-verification.json').write_text(json.dumps(record,indent=2)+'\n')
  assert r.returncode==0,(out/(name+'-'+str(i)+'.log')).read_text()[-4000:]
 layout=json.loads((c/'layout.json').read_text())['fields']
 def field(group,name):return next(x for x in layout[group] if x['name']==name)
 selected={'CTRL_SOURCE_WIDTH':field('ctrlA','bits.source')['width'],'MEM_SOURCE_WIDTH':field('memA','bits.source')['width']}
 for prefix,group,names in [('CTRL_A','ctrlA',['address','mask','data']),('MEM_A','memA',['address','mask'])]:
  for n in names:selected[prefix+'_'+n.upper()+'_LSB']=field(group,'bits.'+n)['lsb']
 for prefix,group in [('CTRL_D','ctrlR'),('MEM_D','memR')]:
  for n in ['denied','data','corrupt']:selected[prefix+'_'+n.upper()+'_LSB']=field(group,'d.bits.'+n)['lsb']
 (c/'layout.h').write_text('#pragma once\n'+''.join(f'constexpr unsigned {n} = {value};\n' for n,value in selected.items()))
 entry['products']={str(c/n):D(c/n) for n in ['native.sv','reference.sv','ControllerTop.sv','layout.h']}
 print('Source-correct original controller prepared',target,selected['CTRL_SOURCE_WIDTH'],selected['MEM_SOURCE_WIDTH'],flush=True)
record.update(status='passed',all_invocations_finished=True)
(out/'emit-verification.json').write_text(json.dumps(record,indent=2)+'\n')
