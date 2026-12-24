from generate import *
import run_batch as rb
import shutil
summary,rows,_=rb.preflight()
old={x['index']:x for x in lines(OUT/'run/ledger.jsonl') if x['event']=='terminal'}
digest=matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt')
binary=OUT/'replay'/digest/'goldengate-circt'
assert matrix.digest(binary)==digest
env=os.environ.copy()
env['RISCV']=str(ROOT/'.conda-env/riscv-tools')
env['PATH']=f"{ROOT/'.conda-env/bin'}:{env['RISCV']}/bin:"+env.get('PATH','')
for i in [10,30,70,524,563,1051]:
    assert old[i]['status']=='audited'
    work=binary.parent/'controls'/str(i)
    cmd=rows[i]['argv'].copy()
    cmd[0]=str(binary)
    cmd[cmd.index('--output-dir')+1]=str(work/'candidate')
    receipt=matrix.execute(cmd,work,1800,env)
    assert receipt['returncode']==0,receipt
    evidence=rb.audit_case(rows[i],work/'candidate')
    products=evidence['products']
    before=old[i]['audit']['products']
    changed=[p for p in set(products)|set(before) if products.get(p)!=before.get(p)]
    print(i,'changed',changed,flush=True)
    write(work/'result.json',dict(index=i,compiler=receipt,audit=evidence,changed=changed))
    if not changed:shutil.rmtree(work/'candidate')
