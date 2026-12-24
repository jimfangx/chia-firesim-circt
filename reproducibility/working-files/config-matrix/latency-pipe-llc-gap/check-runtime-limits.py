from pathlib import Path
import hashlib,json,os,re,subprocess

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent/'runtime-limits'
out.mkdir(exist_ok=False)
base=out.parent/'core-rtl-v2/a32-p32-llc1'
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
text=(base/'tb.sv').read_text()
text=text.replace('integer cycles=0,','integer lowered=0,belowPending=0,readFull=0,writeFull=0;integer cycles=0,',1)
old='for(i=0;i<3000;i++)begin targetFire=($urandom_range(0,4)!=0);'
assert text.count(old)==1
text=text.replace(old,old+'\ntNasti_io_mmReg_readMaxReqs=(i%700<50)?(1+phase%3):32;\ntNasti_io_mmReg_writeMaxReqs=(i%650<60)?(1+phase%3):32;')
old='if(!targetFire)stalls++;if(targetFire && !reset)begin'
assert text.count(old)==1
text=text.replace(old,old+'\nlowered+=(tNasti_io_mmReg_readMaxReqs<32 || tNasti_io_mmReg_writeMaxReqs<32);\nbelowPending+=(native_pendingReads>tNasti_io_mmReg_readMaxReqs || native_pendingAWReq>tNasti_io_mmReg_writeMaxReqs);\nreadFull+=(native_pendingReads>=tNasti_io_mmReg_readMaxReqs);writeFull+=(native_pendingAWReq>=tNasti_io_mmReg_writeMaxReqs);')
old='$display("PASS cycles='
assert text.count(old)==1
text=text.replace(old,'if(lowered<100 || belowPending<10 || readFull<10 || writeFull<10)$fatal(1,"missing runtime-limit coverage");\n$display("LIMITS lowered=%0d belowPending=%0d readFull=%0d writeFull=%0d",lowered,belowPending,readFull,writeFull);\n'+old)
bench=out/'tb.sv';bench.write_text(text)
inputs={str(p):digest(p) for p in [base/'tb.sv',base/'native.sv',base/'source.v',bench]}
tool=root/'.conda-env/bin/verilator'
command=[str(tool),'--binary','--timing','--assert','-Wno-fatal','--top-module','tb','--Mdir',str(out/'obj'),'-j','2',str(bench),str(base/'native.sv'),str(base/'source.v')]
env=dict(os.environ);env['PATH']=str(tool.parent)+':'+env.get('PATH','')
with (out/'build.log').open('w') as log:run=subprocess.run(command,env=env,stdout=log,stderr=subprocess.STDOUT)
assert run.returncode==0,(out/'build.log').read_text()[-5000:]
run=subprocess.run([str(out/'obj/Vtb')],env=env,capture_output=True,text=True)
(out/'run.log').write_text(run.stdout+run.stderr)
record={'status':'passed' if run.returncode==0 else 'failed','build_command':command,'returncode':run.returncode,
 'input_sha256':inputs,'scope':'Additional source/native run changing read/write maxima independently, including lowering maxima below existing pending counts, then restoring capacity before drain. Original source assertions remain enabled.'}
assert all(digest(p)==h for p,h in inputs.items())
if run.returncode==0:record['coverage']={n:int(v,16 if n in ['phases','states'] else 10) for n,v in re.findall(r'(\w+)=([0-9a-f]+)',run.stdout)}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
print(run.stdout+run.stderr,flush=True)
assert run.returncode==0
