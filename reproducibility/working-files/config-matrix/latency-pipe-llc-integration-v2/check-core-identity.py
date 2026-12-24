from pathlib import Path
import hashlib,json,re,subprocess

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent/'core-behavior-identity'
out.mkdir(exist_ok=False)
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
oldroot=out.parent.parent/'latency-pipe-llc-gap'
binary=next((out.parent/'core-rtl').glob('native-test-*'))
firtool=root/'.conda-env/riscv-tools/bin/firtool';cases=[]
for addr,flight,llc in [(32,10,1),(32,32,1),(35,10,1),(35,32,1),(32,10,0)]:
 case=f'a{addr}-p{flight}-llc{llc}';folder=out/case;folder.mkdir()
 old=oldroot/('core-rtl-v2'if llc else'core-rtl-bare')/case/'native.mlir'
 new=folder/'new.mlir';cmd=[str(binary),str(new),str(addr),str(flight),str(llc)]
 r=subprocess.run(cmd,capture_output=True,text=True);assert r.returncode==0,r.stderr
 counts=[];commands=[cmd]
 for name,path in [('old',old),('new',new)]:
  text=path.read_text();lines=text.splitlines(keepends=True)
  assertions=[s for s in lines if re.search(r'\bfirrtl.assert\b',s)]
  assert assertions and all(' : 'in s for s in assertions)
  filtered=''.join(s for s in lines if not re.search(r'\bfirrtl.assert\b',s))
  dest=folder/(name+'-assertions-removed.mlir');dest.write_text(filtered);counts.append(len(assertions))
  command=[str(firtool),str(dest),'--format=mlir','--strip-debug-info','--disable-all-randomization','-o',str(folder/(name+'.sv'))];commands.append(command)
  run=subprocess.run(command,capture_output=True,text=True);assert run.returncode==0,run.stderr[-5000:]
 assert counts[1]==counts[0]+2
 assert (folder/'old.sv').read_bytes()==(folder/'new.sv').read_bytes(),case+' non-assertion hardware changed'
 cases.append({'case':case,'old_assertions':counts[0],'new_assertions':counts[1],
  'hardware_without_diagnostics_byte_identical':True,'commands':commands,
  'input_sha256':{str(p):digest(p)for p in[old,new,binary,firtool]},
  'comparison_sha256':digest(folder/'old.sv')})
 print('Timing-core hardware identity excluding diagnostic statements',case,'passed',flush=True)
(out/'verification.json').write_text(json.dumps({'status':'passed','cases':cases,
 'scope':'All five previously simulated timing-core geometries retain byte-identical hardware after removing only firrtl.assert diagnostic statements before lowering. Exactly two original burst-length assertions were added per case; their predicates/enables are checked separately by the native unit test. No additional simulation cycles credited.'},indent=2)+'\n')
