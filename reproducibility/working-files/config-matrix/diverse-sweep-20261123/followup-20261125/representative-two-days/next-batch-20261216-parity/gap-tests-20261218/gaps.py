"""Generate and validate one board test per uncovered candidate/board pair."""
import csv,sys,zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from generate import *
from audit_history import key
RUN=HERE/'run'
GAPS=OUT/'targeted/requested-gaps.csv'
COMPILER=OUT/'goldengate-circt'
FRONT=read(LOCAL/'tacit-canonical-frontend-reproduction-20261123/inventory.json')
SPECIAL={'chipyard.LargeSPIFlashROMRocketConfig':'spi-public-api-validation-20261122',
         'chipyard.V4096Ara2LaneShuttleConfig':'ara-original-resource-F2-baselines-20261123'}
REJECTION='LoadMem allocation exceeds physical host memory capacity'
def require(ok,msg):
    if not ok: raise ValueError(str(msg))

def inspect_inputs(d,t):
    x=read(d/'result.json')
    require(x['target']==t and x['status']=='elaborated' and x['input_schema']==matrix.INPUT_SCHEMA,d)
    require({'FireSim.fir','FireSim.anno.json','FireSim.frontend.anno.json'}<=x['products'].keys(),d)
    for name,h in x['products'].items():require(matrix.digest(d/name)==h,d/name)
    require(matrix.adaptation_error(d) is None,'No DUT bridges in '+str(d))
    return capacity(read(d/'FireSim.anno.json'))

def save_csv(path,rows):
    with path.open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

def build():
    scan=read(HERE/'scan.json')
    require(not scan['parse_errors'] and not scan['unparsed_platform_profiles'] and scan['key_counts']['executed_raw'],scan)
    seen={(t,b,tuple(o),n) for (t,b,o,n),*ev in lines(HERE/'history.jsonl')}
    require(matrix.digest(COMPILER)==read(OUT/'summary.json')['compiler_sha256'],'compiler')
    require(matrix.digest(Path(FRONT['frontend']))==FRONT['frontend_sha256'],'frontend')
    with zipfile.ZipFile(FRONT['frontend']) as jar:classes=set(jar.namelist())
    with GAPS.open() as f:gaps=list(csv.DictReader(f))
    entries,inputs,frontends=[],{},{}
    for r in gaps:
        t,b=r['target'],r['platform']
        x=read(LOCAL/r['source'])
        require((x['target'],x['platform'])==(t,b),r)
        orig=Path(x['input_dir'])
        d=orig
        if t in SPECIAL:
            d,=[p.parent for p in (LOCAL/SPECIAL[t]/'inputs').glob('*/result.json') if read(p)['target']==t]
        old=read(orig/'result.json')
        pending=old['status']!='elaborated' and t not in SPECIAL
        if pending:
            d=RUN/'inputs'/t
            configs=old['configs'].copy()
            if t=='firechip.chip.FireSimSmallSystemConfig':
                configs.insert(0,'firechip.chip.WithMinimalFireSimDesignTweaks')
            for c in configs:require(c.replace('.','/')+'.class' in classes,c)
            cmd=[FRONT['java'],'-Xmx16G','-cp',FRONT['frontend'],'chipyard.Generator','--target-dir',str(d),
                 '--name','FireSim','--top-module','firechip.chip.FireSim','--configs',','.join(configs)]
            cause=(orig/'stderr.log').read_text(errors='replace').split('Caused by:')[-1].strip().splitlines()[0]
            spec=dict(target=t,configs=configs,command=cmd,directory=str(d),previous_cause=cause)
            require(frontends.setdefault(t,spec)==spec,t)
            n=None
            kind='after_elaboration'
        else:
            if t not in inputs:
                n,regions=inspect_inputs(d,t)
                inputs[t]=dict(directory=str(d),receipt_sha256=matrix.digest(d/'result.json'),bytes=n,regions=regions)
            require(inputs[t]['directory']==str(d),t)
            n=inputs[t]['bytes']
            kind='reject_capacity' if n>HOST_GIB[b]<<30 else 'compile'
            if kind=='compile':require(inputs[t]['regions'],t)
        # Keep the same memory model across platforms for each design.
        memory='LBP32R32W'
        if kind=='compile' and 'Virgo' in t:memory='FCFS16GBQuadRank'
        if kind=='compile' and ('Ara' in t or 'SPIFlash' in t):memory='FRFCFS16GBQuadRank'
        settings=DEFAULTS | (dict(asserts='WithSynthAsserts') if pending else dict(memory=memory))
        case=dict(target=t,platform=b,settings=settings)
        for effective in (True,False):
            require(key(t,b,settings,set(),effective) not in seen,('repeat',case))
        profile_name=profile(b,settings)
        work=RUN/t/b
        cmd=[str(COMPILER),str(d/'FireSim.fir'),'--annotation-file',str(d/'FireSim.anno.json'),
             '--output-dir',str(work/'candidate'),'--compile-baseline','--platform-config',profile_name,
             '--nic-mode=normal','--output-filename-base','FireSim-generated']
        entries.append(dict(case=case,kind=kind,previous=r['november_baseline'],previous_source=r['source'],
                            profile=profile_name,argv=cmd,input_dir=str(d),work=str(work),requested_bytes=n,
                            available_bytes=HOST_GIB[b]<<30,timeout=21600 if '64Mega' in t else 5400))
    entries.sort(key=lambda e:(['compile','reject_capacity','after_elaboration'].index(e['kind']),
                               '64Mega' in e['case']['target'],e['case']['target'],e['case']['platform']))
    require(len(entries)==len({(e['case']['target'],e['case']['platform']) for e in entries})==183,'coverage')
    return dict(compiler_sha256=matrix.digest(COMPILER),frontend_sha256=FRONT['frontend_sha256'],
                gaps_sha256=matrix.digest(GAPS),history_sha256=matrix.digest(HERE/'history.jsonl'),
                inputs=inputs,frontends=frontends,tests=entries)
def check():
    saved=read(HERE/'manifest.json')
    require(saved==build(),'manifest or input mismatch')
    require(os.access(COMPILER,os.X_OK) and os.access(FRONT['java'],os.X_OK),'tool unavailable')
    print('Verified',len(saved['tests']),'cases',Counter(e['kind'] for e in saved['tests']),
          len(saved['inputs']),'input sets',len(saved['frontends']),'shared frontend tests',flush=True)
    return saved
if __name__=='__main__':
    if sys.argv[1:]==['--generate']:
        require(not RUN.exists(),'run already exists')
        data=build()
        write(HERE/'manifest.json',data)
        save_csv(HERE/'matrix.csv',[dict(index=i,target=e['case']['target'],platform=e['case']['platform'],
                 previous=e['previous'],test=e['kind'],profile=e['profile'],requested_MiB=e['requested_bytes']>>20 if e['requested_bytes'] is not None else '',
                 available_MiB=e['available_bytes']>>20,source=e['previous_source']) for i,e in enumerate(data['tests'])])
        save_csv(HERE/'frontends.csv',[dict(target=t,boards=sum(e['case']['target']==t for e in data['tests']),
                  previous_cause=x['previous_cause'],configs=','.join(x['configs'])) for t,x in data['frontends'].items()])
    check()
