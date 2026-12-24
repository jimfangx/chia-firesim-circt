from common import *
from guard import live,terminate,farms,tags
import signal

def check_inputs(t):
    spec=design(t)
    folder=D/'workloads'/t
    manifest=folder/'runtime-inputs.json'
    assert fs.record(manifest)==farms[t]['inputs']
    info=read(manifest)
    for k in ('bootbinary','rootfs','runtime','workload_json','linux_preparation','template'):
        if fs.record(info[k]['path'])!=info[k]:raise ValueError(k+' changed')
    runtime=folder/'runtime.yaml'
    cfg=yaml.safe_load(runtime.read_text())
    overrides=cfg['run_farm']['recipe_arg_overrides']
    assert overrides['run_farm_tag']==tags[t] and overrides['run_farm_hosts_to_use']==[{'f2.6xlarge':1}]
    assert not cfg['metasimulation']['metasimulation_enabled'] and cfg['workload']['terminate_on_completion']
    assert cfg['target_config']['default_hw_config']==spec['recipe_name']
    return runtime
def guard_current():
    gs=read(D/'guard-status.json')
    if time.time()-gs['epoch']>75:raise RuntimeError('cleanup monitor is not current')
    os.kill(gs['pid'],0)
def cleanup(t,d,extra):
    # FireSim requests teardown on guest exit. Explicitly sweep the exact farm
    # afterwards, including partial launches and stopped instances.
    try:fs.run_manager(repo,d,'terminaterunfarm',recipes,[*extra,'-q'],timeout=240)
    except Exception:traceback.print_exc()
    empty=0
    while empty<3:
        try:
            remaining=terminate([t],'worker cleanup')
            empty=0 if remaining else empty+1
            write(d/'cleanup.json',dict(time=now(),tag=tags[t],hosts=remaining,verified=empty>=3))
        except Exception:
            traceback.print_exc()
            empty=0
        if empty<3:time.sleep(10)
def check_uart(path,agfi):
    hw=path.with_name('HW_CFG_SUMMARY').read_text()
    if not re.search(r'^AGFI: '+re.escape(agfi)+r'\s*$',hw,re.M):raise ValueError('wrong AGFI in results')
    text=path.read_text(errors='replace')
    fs.validate_uart(text)
    return int(re.search(r'Target Cycles Emulated:\s*(\d+)',text)[1])
def run(t):
    d=D/t
    runtime=check_inputs(t)
    built=read(d/'built.json')
    for k in ['manifest','hwdb']:
        if fs.record(built[k]['path'])!=built[k]:raise ValueError('build changed: '+k)
    hw=d/'candidate-hwdb.yaml'
    extra=['-c',str(runtime),'-a',str(hw)]
    guard_current()
    if live([t]) or (d/'lease.json').exists():raise RuntimeError('prior launch for this tag')
    lease=dict(pid=os.getpid(),start=Path('/proc/self/stat').read_text().split()[21],
               tag=tags[t],expires=time.time()+7400)
    try:
        write(d/'lease.json',lease)
        for action,limit in [('launchrunfarm',1200),('infrasetup',1800),('runworkload',3600)]:
            guard_current()
            state(t,action,tag=tags[t])
            fs.run_manager(repo,d,action,recipes,extra,timeout=limit)
            if action=='launchrunfarm':
                hosts=live([t])
                if len(hosts)!=1:raise RuntimeError('expected one F2 host, observed '+str(hosts))
                write(d/'instances.json',hosts)
        logs=[p for p in (deploy/'results-workload').glob('*'+tags[t]+'*/*/uartlog') if tags[t] in str(p)]
        if len(logs)!=1:raise RuntimeError('expected one tagged UART log, found '+str(len(logs)))
        cycles=check_uart(logs[0],built['agfi'])
        for f in ['uartlog','HW_CFG_SUMMARY']:shutil.copy2(logs[0].with_name(f),d/f)
        write(d/'workload.json',dict(agfi=built['agfi'],uart=fs.record(logs[0]),cycles=cycles,linux_boot_and_poweroff=True))
    finally:
        state(t,'terminating')
        write(d/'lease.json',dict(lease,release=True))
        cleanup(t,d,extra)
    state(t,'passed',cycles=cycles,cleanup_verified=True)
def interrupted(sig,frame):
    signal.signal(signal.SIGTERM,signal.SIG_IGN)
    signal.signal(signal.SIGINT,signal.SIG_IGN)
    raise InterruptedError(sig)
if __name__=='__main__':
    t=sys.argv[1]
    assert t in targets
    handler=lock('worker-'+t)
    signal.signal(signal.SIGINT,interrupted)
    signal.signal(signal.SIGTERM,interrupted)
    try:run(t)
    except Exception as exc:
        traceback.print_exc()
        state(t,'run_error',error=str(exc))
        sys.exit(1)
