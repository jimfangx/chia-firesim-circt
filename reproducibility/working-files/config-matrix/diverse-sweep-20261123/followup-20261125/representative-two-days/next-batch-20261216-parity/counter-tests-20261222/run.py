"""Preflight by default. Use --run for serial execution with resume."""
import argparse,shutil,time
from verify import *
sys.path.append(str(G))
from gaps import FRONT,inspect_inputs
import run_batch as rb

def elaborate(spec,env):
    d=Path(spec['directory'])
    if (d/'result.json').is_file():
        result=read(d/'result.json')
        require(result['command']==spec['command'] and result['frontend_sha256']==FRONT['frontend_sha256'],d)
        return result
    if d.exists():d.rename(d.with_name(d.name+'-interrupted-'+str(time.time_ns())))
    with (LOCAL/'frontend.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if 'Vexii' in spec['target']:
            cache=RUN/'sbt'
            cache.mkdir(exist_ok=True)
            opts=f'-Duser.home={cache} -Dsbt.global.base={cache}/.sbt -Dsbt.boot.directory={cache}/boot -Dsbt.ivy.home={cache}/ivy'
            env=dict(env,SBT_OPTS=opts,COURSIER_CACHE=str(cache/'coursier'))
        result=matrix.execute(spec['command'],d,1800,env)
        result.update(status='elaboration_failed',configs=spec['configs'],target=spec['target'],
                      frontend_sha256=FRONT['frontend_sha256'],input_schema=matrix.INPUT_SCHEMA,products={})
        if result['returncode']==0:
            try:
                extra,resources=matrix.snapshot_blackboxes(d)
                for k in ('FireSim.fir','FireSim.anno.json'):
                    require((d/k).stat().st_size>0,k)
                    extra[k]=matrix.digest(d/k)
                result.update(products=extra,resources=resources)
                issue=matrix.adaptation_error(d)
                widgets=[a['widgetClass'] for a in read(d/'FireSim.anno.json') if a.get('widgetClass')]
                require(not issue and any(w.split('.')[-1] not in ('PeekPokeBridgeModule','ClockBridgeModule','ResetPulseBridgeModule') for w in widgets),issue or 'No observable target bridge')
                result['status']='elaborated'
            except Exception as exc:
                result.update(status='adaptation_failed',diagnostic=repr(exc))
    write(d/'result.tmp',result)
    (d/'result.tmp').replace(d/'result.json')
    return result

def audit(row,output):
    ann=read(Path(row['input_dir'])/'FireSim.anno.json')
    _,regions=capacity(ann)
    counts=Counter(a['widgetClass'].split('.')[-1] for a in ann if a.get('widgetClass'))
    checks=dict(fased_models=len(regions),fased_regions=regions,counter_labels=row['labels'],host_id_reuse=None,
                blockdev_widgets=counts['BlockDevBridgeModule'],nic_widgets=counts['SimpleNICBridgeModule'],
                ctc_widgets=counts['CTCBridgeModule'],debugrob_endpoints=[])
    return rb.audit_outputs(dict(case=row['case'],effective_profile=row['profile'],audit=checks),output)

def execute(row,env):
    d=Path(row['work'])
    candidate=d/'candidate'
    if d.exists():d.rename(d.with_name(d.name+'-interrupted-'+str(time.time_ns())))
    result=matrix.execute(row['argv'],d,row['timeout'],env)
    out=dict(compiler=result,status='failed')
    if result['timeout']:
        out['diagnostic']='timeout'
    elif result['returncode']==2 and (d/'stderr.log').read_text().startswith('usage:'):
        raise RuntimeError('Compiler rejected command line, stopping batch')
    elif result['returncode']!=0:
        out['diagnostic']='compiler failed'
    else:
        try:
            out['audit']=audit(row,candidate)
            if row['labels']:
                widget='AutoCounterBridgeModule' if row['case']['settings']['counter']=='WithAutoCounter' else 'PrintBridgeModule'
                require(out['audit']['debug_widgets'][widget]>0,widget)
            out['status']='audited'
        except Exception as exc:out['diagnostic']=repr(exc)
    return out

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
        done={e['index']:e['status'] for e in past if e['event']=='terminal'}
        deps={}
        with log.open('a') as f:
            for i,row in enumerate(data['tests']):
                if i in done or stage not in ('all',row['kind']):continue
                t=row['case']['target']
                info=dict(index=i,case=row['case'],manifest_sha256=digest)
                if row['kind']=='counter':
                    info['selected_labels']=row['labels']
                if row['kind']=='frontend':
                    if t not in deps:
                        deps[t]=elaborate(data['frontends'][t],env)
                        if deps[t]['status']=='elaborated':inspect_inputs(Path(row['input_dir']),t)
                    if deps[t]['status']!='elaborated':
                        rb.runner.record(f,'blocked',**info,reason=deps[t]['status'])
                        print(i,t,'blocked',deps[t]['status'],flush=True)
                        continue
                    info['frontend_receipt_sha256']=matrix.digest(Path(row['input_dir'])/'result.json')
                rb.runner.record(f,'started',**info)
                out=execute(row,env)
                rb.runner.record(f,'terminal',**info,**out)
                done[i]=out['status']
                print(i,t,row['case']['platform'],done[i],flush=True)
                if done[i]=='audited':shutil.rmtree(Path(row['work'])/'candidate')
        print(dict(Counter(done.values())),len(data['tests'])-len(done),'without compiler result')
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',action='store_true')
    parser.add_argument('--stage',choices=['counter','frontend','all'],default='all')
    args=parser.parse_args()
    data=check()
    if args.run:run(data,args.stage)
