from pathlib import Path
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.loads((out/'emitter-build.json').read_text())
assert build['status']=='passed' and all(digest(p)==h for p,h in build['input_sha256'].items())
assert digest(out/'emit-controller')==build['emitter_sha256']
record={'status':'running','cases':[],'input_sha256':{str(p):digest(p) for p in [out/'emit-controller',out/'emitter-build.json',Path(__file__)]},'all_invocations_finished':False,'full_matrix_complete':False}
for name in ['large-rom','small-rw']:
    case=out/name
    fidelity=json.loads((case/'source-fidelity.json').read_text());assert fidelity['status']=='passed' and fidelity['identical_reachable_definitions']==12
    for p in [case/'controller.fir',case/'controller.anno.json',case/'source-fidelity.json']:
        record['input_sha256'][str(p)]=digest(p)
    commands=[[str(out/'emit-controller'),str(case/'controller.fir'),str(case/'controller.anno.json'),str(case/'native.sv')],
              [str(root/'.conda-env/riscv-tools/bin/firtool'),'--format=fir','--verilog','--disable-all-randomization',str(case/'controller.fir'),'-o',str(case/'reference.sv')],
              ['python3',str(out/'wrap.py'),'--case',str(case)]]
    entry={'name':name,'commands':commands,'steps':[]};record['cases'].append(entry)
    for i,cmd in enumerate(commands):
        with (case/(str(i)+'-normalized-emit.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
        entry['steps'].append({'returncode':r.returncode})
        (out/'emit-verification.json').write_text(json.dumps(record,indent=2)+'\n')
        assert r.returncode==0,(case/(str(i)+'-normalized-emit.log')).read_text()[-4500:]
    entry['products']={str(p):digest(p) for p in [case/'native.sv',case/'reference.sv',case/'ControllerTop.sv']}
    print('Original SPI controller emitted independently and natively',name,flush=True)
assert all(digest(p)==h for p,h in record['input_sha256'].items())
record.update(status='passed',all_invocations_finished=True)
(out/'emit-verification.json').write_text(json.dumps(record,indent=2)+'\n')
