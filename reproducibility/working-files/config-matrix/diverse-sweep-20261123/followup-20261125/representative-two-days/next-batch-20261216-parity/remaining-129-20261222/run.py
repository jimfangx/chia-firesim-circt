"""Default to preflight. Pass --run to launch serially."""
import argparse,runpy,time
from plan import *
import run_batch as rb
# Use the same bridge extraction and compiler output checks as the December 18 batch.
previous=runpy.run_path(str(G/'run.py'))

def check():
    data=read(HERE/'manifest.json')
    require(data==build(),'manifest or input changed')
    report=read(HERE/'standalone-audit.json')
    require(report['manifest']==matrix.digest(HERE/'manifest.json') and
            not any(report[k] for k in ['errors','unparsed','overlaps']),'history conflicts')
    with tempfile.TemporaryDirectory() as tmp:
        for row in data['tests']:
            args=row['argv'].copy()
            require(args[2:7:2]==['--annotation-file','--output-dir','--compile-baseline'],args)
            args[1]=tmp+'/absent.fir'
            args[5]=tmp+'/out'
            result=subprocess.run(args,capture_output=True,text=True,timeout=20)
            require(result.returncode==1 and 'cannot read FIRRTL file: '+args[1] in result.stderr,
                    f"case {row['index']} CLI rejected: {result.stderr[:200]}")
    print('Verified',len(data['tests']),'command lines,',len(data['frontends']),'frontend recipes,',
          len(data['inputs']),'pinned inputs. No recorded duplicates.',flush=True)
    return data

def frontend(spec,env):
    if 'sbt_boot' in spec:
        cache=RUN/'sbt'
        cache.mkdir(exist_ok=True)
        boot=cache/'boot'
        if not (boot/'scala-2.12.17').exists():
            shutil.copytree(Path(spec['sbt_boot'])/'scala-2.12.17',boot/'scala-2.12.17')
        opts=f"-Dsbt.version={spec['sbt_version']} -Duser.home={cache} -Dsbt.global.base={cache}/.sbt -Dsbt.boot.directory={boot} -Dsbt.ivy.home={cache}/ivy"
        env=dict(env,SBT_OPTS=opts,COURSIER_CACHE=str(cache/'coursier'))
    result=previous['elaborate'](spec,env)
    if result['status']!='elaborated':return result['status'],None
    n,regions=inspect_inputs(Path(spec['directory']),spec['target'])
    if spec['expected_bytes'] is not None and n!=spec['expected_bytes']:
        return 'unexpected memory allocation',n
    return 'ready',n

def run(data,stage):
    RUN.mkdir(exist_ok=True)
    env=os.environ.copy()
    env['RISCV']=str(ROOT/'.conda-env/riscv-tools')
    env['PATH']=str(ROOT/'.conda-env/bin')+':'+env['RISCV']+'/bin:'+env.get('PATH','')
    digest=matrix.digest(HERE/'manifest.json')
    with (RUN/'runner.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        log=RUN/'ledger.jsonl'
        past=list(lines(log)) if log.exists() else []
        require(all(x['manifest_sha256']==digest for x in past),'ledger manifest mismatch')
        done={e['index']:e['status'] for e in past if e['event'] in ('terminal','blocked')}
        deps={}
        with log.open('a') as f:
            for i,row in enumerate(data['tests']):
                if i in done or stage not in ('all',row['kind']):continue
                t,b=row['case']['target'],row['case']['platform']
                dep=row['dependency']
                info=dict(index=i,case=row['case'],manifest_sha256=digest,stage=row['kind'],change=row['change'])
                if dep:
                    if dep not in deps:deps[dep]=frontend(data['frontends'][dep],env)
                    status,n=deps[dep]
                else:
                    status,n='ready',data['inputs'][t]['bytes']
                info.update(frontend_receipt_sha256=matrix.digest(Path(row['input_dir'])/'result.json'),actual_bytes=n)
                if status=='ready' and n>row['available_bytes']:status='over capacity'
                if status!='ready':
                    rb.runner.record(f,'blocked',**info,status='blocked',reason=status)
                    done[i]='blocked'
                    print(i,t,b,'blocked',status,flush=True)
                    continue
                rb.runner.record(f,'started',**info)
                out=previous['execute'](row,env)
                candidate=Path(row['work'])/'candidate'
                if out['status']=='audited' and row['kind']=='clock':
                    try:
                        out['audit']['dut_bridges']=check_clock(t,read(candidate/'post-bridge-extraction-all.json'))
                    except Exception as exc:out.update(status='failed',diagnostic=repr(exc))
                rb.runner.record(f,'terminal',**info,**out)
                done[i]=out['status']
                print(i,t,b,done[i],flush=True)
                if done[i]=='audited':shutil.rmtree(candidate)
        print(dict(Counter(done.values())),len(data['tests'])-len(done),'remaining')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--run',action='store_true')
    p.add_argument('--stage',choices=['all','clock','frontend','memory'],default='all')
    args=p.parse_args()
    data=check()
    if args.run:run(data,args.stage)
