from generate import *
import run_batch as rb
i=int(sys.argv[1])
r=list(lines(OUT/'cases.jsonl'))[i]
w=OUT/('probe-'+str(i)+'-'+sys.argv[2])
cmd=r['argv'].copy()
cmd[cmd.index('--output-dir')+1]=str(w/'candidate')
cmd.append('--control-address-bits='+sys.argv[2])
env=os.environ.copy()
env['RISCV']=str(ROOT/'.conda-env/riscv-tools')
env['PATH']=f"{ROOT/'.conda-env/bin'}:{env['RISCV']}/bin:"+env['PATH']
ret=matrix.execute(cmd,w,1800,env)
write(w/'result.json',ret)
print(ret['returncode'],(w/'stderr.log').read_text()[-600:])
if not ret['returncode']:
 write(w/'audit.json',rb.audit_case(r,w/'candidate'))
