from pathlib import Path
import sys,re,json,subprocess,os,hashlib
ROOT=Path.cwd();sys.path.insert(0,str(ROOT/'.local/config-matrix/v80'));from verify import module,ports
w=ROOT/'.local/config-matrix/vcu118/native-crossbar';env=dict(os.environ);env['PATH']=str(ROOT/'.conda-env/bin')+':'+env['PATH']
results=[]
for channels in [1,2]:
 for flight in [1,2]:
  stem=w/f'native-{channels}ch-flight{flight}';fir=stem.with_suffix('.mlir');native=stem.with_suffix('.sv')
  cmd=[str(ROOT/'.conda-env/riscv-tools/bin/firtool'),'--format=mlir',str(fir),'--disable-all-randomization','--strip-debug-info','-o',str(native)];p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60);stem.with_suffix('.lower.log').write_text(p.stdout)
  if p.returncode:print(p.stdout[-2400:]);raise SystemExit(p.returncode)
  ref=ROOT/f'.local/config-matrix/vcu118/scala-reference/source-xbar-{channels}ch-flight{flight}.sv';text=ref.read_text();names=re.findall(r'^module\s+(\w+)',text,re.M);lookup={n:'Ref_'+n for n in names};text=re.sub(r'\b(?:'+ '|'.join(map(re.escape,names))+r')\b',lambda m:lookup[m[0]],text);renamed=stem.with_suffix('.ref.sv');renamed.write_text(text)
  fields=ports(module(native.read_text(),'GGHostMemoryCrossbar'));expected=ports(module(text,'Ref_HostMemoryXbarReference'));assert fields==expected,({k:v for k,v in fields.items() if expected.get(k)!=v},{k:v for k,v in expected.items() if fields.get(k)!=v})
  declarations=['module tb;','logic clock=0,reset=1;'];nb=[];rb=[];drive=[];checks=[]
  for n,(direction,width) in fields.items():
   wt=f'[{width-1}:0] ' if width>1 else ''
   if n in ['clock','reset']:nb.append(f'.{n}({n})');rb.append(f'.{n}({n})');continue
   if direction=='input':
    declarations.append('logic '+wt+n+'=0;');nb.append(f'.{n}({n})');rb.append(f'.{n}({n})');drive.append(f'{n}=random64();')
   else:
    declarations.append('logic '+wt+'n_'+n+',r_'+n+';');nb.append(f'.{n}(n_{n})');rb.append(f'.{n}(r_{n})');checks.append(f'if(n_{n}!==r_{n})$fatal(1,"cycle=%0d {n}: native=%h ref=%h",cycle,n_{n},r_{n});')
  declarations+=['GGHostMemoryCrossbar dut('+','.join(nb)+');','Ref_HostMemoryXbarReference refDUT('+','.join(rb)+');',r'''
  longint unsigned seed=64'h6813af26b879d401;
  function automatic longint unsigned random64();
    seed^=seed<<13;seed^=seed>>7;seed^=seed<<17;return seed;
  endfunction
  initial begin
    #1;clock=1;#1;clock=0;#1;
    for(int cycle=0;cycle<12000;cycle++)begin
      reset=(cycle%127)==0;
''']+drive+['#1;']+checks+['#1;clock=1;#1;clock=0;#1;','end',f'$display("PASS differential channels={channels} flight={flight} cycles=12000 outputs={len(checks)}");','$finish;end','endmodule']
  tb=stem.with_suffix('.tb.sv');tb.write_text('\n'.join(declarations))
  obj=w/f'obj-{channels}ch-flight{flight}';cmd=[str(ROOT/'.conda-env/bin/verilator'),'--binary','--timing','-DSYNTHESIS','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(obj),str(native),str(renamed),str(tb)]
  p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,env=env,timeout=180);stem.with_suffix('.verilator.log').write_text(p.stdout)
  if p.returncode:print(p.stdout[-2400:]);raise SystemExit(p.returncode)
  p=subprocess.run([str(obj/'Vtb')],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=60);stem.with_suffix('.replay.log').write_text(p.stdout);print(p.stdout[-2200:],flush=True)
  if p.returncode:raise SystemExit(p.returncode)
  results.append({'channels':channels,'flight':flight,'cycles':12000,'compared_outputs':len(checks),'scope':'Arbitrary cycle vectors including invalid payload and illegal protocol events; protocol assertions disabled in both models. Separate legal-traffic assertion checks still required.','sources':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [fir,native,ref,tb]}})
(w/'differential-verification.json').write_text(json.dumps({'passed':True,'cycles':48000,'rows':results},indent=2)+'\n')
