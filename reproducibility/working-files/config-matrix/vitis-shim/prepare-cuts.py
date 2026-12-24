from pathlib import Path
import hashlib,json,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/vitis-shim';rows={}
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for label in ['memory0-stream0','memory0-stream1','memory1-stream0','memory1-stream1']:
 source=w/label/'VitisShim.fir';text=source.read_text()
 modules={m[2]:m[0] for m in re.findall(r'(?m)(^  ((?:extmodule|module)) (\w+) :\n(?:(?!^  (?:extmodule|module) ).*\n)*)',text)}
 # The boundary cut preserves the entire original shim/helper statements.
 # Normalize only empty ports, the single memory vector element, and the
 # abstract Reset port whose unique driver is the Boolean synchronizer output.
 fpga=modules['FPGATop'];ports=[]
 for line in fpga.splitlines()[1:]:
  if not re.match(r'    (input|output) ',line):continue
  if re.match(r'    output (auto|qsfp) ',line):continue
  line=line.replace('input reset : Reset','input reset : UInt<1>')
  if 'output mem :' in line:
   if '}[0]' in line:continue
   assert '}[1]' in line
   line=line.replace('output mem :','output mem_0 :').replace('}[1]','}')
  ports.append(line)
 ext='  extmodule FPGATop :\n'+'\n'.join(ports)+'\n    defname = FPGATop\n\n'
 keep=[ext]+[v for k,v in modules.items() if k in ['firesim_clocking','xpm_cdc_sync_rst','ctrl_cdc','host_mem_cdc','AXI42NastiIdentityModule','VitisShim']]
 assert len(keep)==6+int('memory1' in label),(label,len(keep))
 cut='FIRRTL version 1.2.0\ncircuit VitisShim :\n'+'\n'.join(keep)
 cut=cut.replace('top.mem[0]','top.mem_0')
 cut='\n'.join(line for line in cut.splitlines() if not re.match(r'    output auto :',line))+'\n'
 out=w/label/'boundary-cut.fir';out.write_text(cut)
 cmd=[str(r/'.conda-env/riscv-tools/bin/firtool'),str(out),'--ir-fir','--preserve-aggregate=all','--preserve-values=all','--disable-all-randomization','-o',str(out.with_suffix('.mlir'))]
 with (w/(label+'-cut.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 print(label,p.returncode,flush=True)
 if p.returncode:print((w/(label+'-cut.log')).read_text()[-4000:])
 assert not p.returncode
 rows[label]={'command':cmd,'source_sha256':sha(source),'cut_sha256':sha(out),'mlir_sha256':sha(out.with_suffix('.mlir')),'whole_reference_rtl_has_shim': 'module VitisShim(' in (w/label/'VitisShim.v').read_text()}
(w/'boundary-cuts.json').write_text(json.dumps(rows,indent=2)+'\n')
