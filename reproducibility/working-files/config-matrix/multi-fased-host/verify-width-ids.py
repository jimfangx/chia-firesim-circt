from pathlib import Path
import hashlib,importlib.util,json,re,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-host';test=root/'sims/firesim/sim/goldengate-circt/test/Transforms/FASEDHostWidthAdapterRTLTest.py'
spec=importlib.util.spec_from_file_location('legacy_width',test);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
metadata=json.loads((w/'width-test.json').read_text());fixture=Path(metadata['path']);assert sha(fixture)==metadata['sha256'];rows=[]
for bits,width in [(1,32),(3,8),(7,128),(7,512)]:
 out=w/'width-id-rtl'/f'id{bits}-data{width}';out.mkdir(parents=True,exist_ok=True)
 commands=[[str(fixture),str(width),str(out/'native.mlir'),str(bits)],[str(root/'.conda-env/riscv-tools/bin/firtool'),str(out/'native.mlir'),'--format=mlir','--disable-all-randomization','--strip-debug-info','-o',str(out/'native.sv')]]
 for i,cmd in enumerate(commands):
  with (out/f'command-{i}.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
 tb=mod.testbench((out/'native.sv').read_text(),width);tb=re.sub(r"(?<![0-9])4'",str(bits)+"'",tb);hi=1<<(bits-1);id0,id1=(0,1) if bits==1 else ((hi+1)&((1<<bits)-1),(1<<bits)-1)
 tb=tb.replace('i==0?3:5',f'i==0?{id0}:{id1}').replace('choose==0?3:5',f'choose==0?{id0}:{id1}').replace(f"in_aw_bits_id={bits}'(t%16)",f"in_aw_bits_id={bits}'(t%{1<<bits}+{hi})").replace(f"out_b_bits_id={bits}'(t)",f"out_b_bits_id={bits}'(t+{hi})");(out/'tb.sv').write_text(tb)
 commands+=[[str(root/'.conda-env/bin/verilator'),'--binary','--timing','--assert','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(out/'obj'),str(out/'native.sv'),str(out/'tb.sv')],[str(out/'obj/Vtb')]]
 for i,cmd in enumerate(commands[2:],2):
  with (out/f'command-{i}.log').open('w') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=900)
 log=(out/'command-3.log').read_text();assert 'PASS' in log and 'writes=48 reads=30 ' in log
 rows.append({'passed':True,'id_bits':bits,'data_bits':width,'selected_read_ids':[id0,id1],'writes':48,'reads':30,'commands':commands,'artifact_sha256':{str(p):sha(p) for p in [out/'native.mlir',out/'native.sv',out/'tb.sv',out/'command-3.log']}});print('PASS',bits,width,flush=True)
(w/'width-id-verification.json').write_text(json.dumps({'passed':True,'fixture_sha256':metadata['sha256'],'scope':'Independent functional scoreboards for beat splitting/assembly, lane strobes, ordering and ID transport. Reuses the existing causal converter test with full-width ID selections. FIRRTL lowered with firtool; no original-source cycle-equivalence or production-emitter claim for this converter-only suite.','legacy_scoreboard_source':str(test),'legacy_scoreboard_sha256':sha(test),'cases':rows},indent=2)+'\n')
