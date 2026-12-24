from pathlib import Path
import hashlib,json,os,re,subprocess,time
root=Path.cwd();work=root/'.local/config-matrix/fased-multi-control';out=work/'decoder-rtl';out.mkdir(exist_ok=True)
firtool=root/'.conda-env/riscv-tools/bin/firtool';verilator=root/'.conda-env/bin/verilator';env=dict(os.environ);env['PATH']=str(verilator.parent)+':'+env['PATH']
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def balanced(s,start):
 stack=[];quote=False;escape=False;opening={'{':'}','[':']','(':')'}
 for i in range(start,len(s)):
  c=s[i]
  if quote:
   if escape:escape=False
   elif c=='\\':escape=True
   elif c=='"':quote=False
   continue
  if c=='"':quote=True
  elif c in opening:stack.append(opening[c])
  elif c in '}])':
   assert stack.pop()==c
   if not stack:return s[start:i+1],i+1
 raise AssertionError('unbalanced')
def run(cmd,log):
 with log.open('w') as f:r=subprocess.run(list(map(str,cmd)),stdout=f,stderr=subprocess.STDOUT,env=env,timeout=300)
 assert r.returncode==0,(cmd,log)
results=[];seen=set()
while True:
 for receipt in sorted((work/'progress').glob('*/result.json')):
  if receipt in seen:continue
  d=json.loads(receipt.read_text());assert d['returncode']!=0 and not d['timeout']
  name=receipt.parent.name;case=out/name;case.mkdir(exist_ok=True);source=receipt.parent/'candidate/post-fame-control-address-decode.mlir';s=source.read_text()
  m=re.search(r'(?m)^\s*firrtl.module @GGControlAddressDecode\(',s);assert m
  start=s.index('firrtl.module',m.start());_,end=balanced(s,s.index('(',start));header=s[start:end]
  attrs,end=balanced(s,s.index('{',end));_,end=balanced(s,s.index('{',end));definition=s[start:end]
  array,_=balanced(attrs,attrs.index('[',attrs.index('goldengate.controlRegions')));regions=[]
  for row in re.findall(r'\{([^{}]+)\}',array):
   regions.append({'name':json.loads(re.search(r'name = ("[^\"]+")',row)[1]),'start':int(re.search(r'start = (\d+)',row)[1]),'size':int(re.search(r'size = (\d+)',row)[1]),'slave':int(re.search(r'slave = (\d+)',row)[1])})
  n=len(regions);assert [r['slave'] for r in regions]==list(range(n));width=int(re.search(r'%aw_addr: !firrtl.uint<(\d+)>',header)[1]);target_width=max(1,n.bit_length())
  addresses={0,(1<<width)-1}
  for region in regions:
   addresses.update((region['start']-1,region['start'],region['start']+region['size']-1,region['start']+region['size']))
   if region['name'].startswith('FASEDMemoryTimingModel_'):addresses.update(range(region['start'],region['start']+region['size'],4))
  addresses=sorted(a for a in addresses if 0<=a<1<<width)
  def expected(a):
   matches=[r['slave'] for r in regions if r['start']<=a<r['start']+r['size']];assert len(matches)<=1
   return (1<<matches[0],matches[0],0) if matches else (0,n,1)
  lines=['module tb;',f'logic [{width-1}:0] aw_addr,ar_addr;wire [{n-1}:0] aw_route,ar_route;wire [{target_width-1}:0] aw_target,ar_target;wire aw_error,ar_error;',
    'GGControlAddressDecode dut(.*);','initial begin']
  for i,a in enumerate(addresses):
   b=addresses[-i-1];wa,ta,ea=expected(a);wr,tr,er=expected(b)
   lines.append(f"aw_addr={width}'d{a};ar_addr={width}'d{b};#1;if(aw_route!=={n}'d{wa}||aw_target!=={target_width}'d{ta}||aw_error!==1'd{ea}||ar_route!=={n}'d{wr}||ar_target!=={target_width}'d{tr}||ar_error!==1'd{er})$fatal(1,\"decoder mismatch case {i}\");")
  lines+=['$display("decoder comparisons '+str(2*len(addresses))+' passed");$finish;end endmodule']
  mlir=case/'decode.mlir';sv=case/'decode.sv';tb=case/'tb.sv';mlir.write_text('module { firrtl.circuit "GGControlAddressDecode" {\n'+definition+'\n} }\n');tb.write_text('\n'.join(lines)+'\n')
  run([firtool,'--format=mlir',mlir,'--disable-all-randomization','--strip-debug-info','-o',sv],case/'lower.log')
  run([verilator,'--binary','--timing','-Wno-fatal','-j','2','--top-module','tb','--Mdir',case/'obj',sv,tb],case/'build.log')
  run([case/'obj/Vtb'],case/'run.log');assert f'decoder comparisons {2*len(addresses)} passed' in (case/'run.log').read_text()
  results.append({'name':name,'target':d['target'],'platform':d['platform'],'memory':d['settings']['memory'],'regions':n,'address_bits':width,'actual_aw_ar_comparisons':2*len(addresses),'source_snapshot':str(source),'source_snapshot_sha256':sha(source),'receipt_sha256':sha(receipt),'artifacts':{str(p):sha(p) for p in [mlir,sv,tb,case/'run.log']}});seen.add(receipt)
  print(name,2*len(addresses),'actual AW/AR comparisons passed',flush=True)
 if (work/'native-results.json').exists() and len(seen)==len(list((work/'progress').glob('*/result.json'))):break
 time.sleep(5)
assert len(results)==7
record={'passed':True,'compiler_sha256':json.loads((work/'compiler.json').read_text())['sha256'],'production_decoder_cases':len(results),'actual_aw_ar_comparisons':sum(r['actual_aw_ar_comparisons'] for r in results),'runs':results,'scope':'Extract actual CIRCT decoder modules from the seven production probe snapshots, lower them with firtool and execute the generated RTL with Verilator. Check independent AW and AR routes, encoded slave indices and decode errors for every FASED bank word, all global region boundaries and the maximum host control address. This does not claim per-model FASED engines or late MCR binding.'}
(work/'decoder-rtl-verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='runs'}),flush=True)
