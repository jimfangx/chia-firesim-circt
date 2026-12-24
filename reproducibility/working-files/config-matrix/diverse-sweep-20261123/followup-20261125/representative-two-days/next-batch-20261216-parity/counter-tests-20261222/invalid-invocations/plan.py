from common import *
from prepare import pairs
from copy import deepcopy
def plan():
    scan=read(HERE/'scan.json')
    assert not scan['parse_errors'] and not scan['unparsed_platform_profiles']
    assert matrix.digest(compiler)==read(G/'manifest.json')['compiler_sha256']
    history={(t,b,tuple(o),n) for (t,b,o,n),*v in lines(HERE/'history.jsonl')}
    rows=[]
    inputs={}
    def add(t,b,d,settings,labels,stage):
        k=key(t,b,settings,set(),False)
        assert k not in history,(t,b,settings)
        history.add(k)
        p=profile(b,settings)
        w=RUN/('test-%03d'%len(rows))
        cmd=[str(compiler),str(d/'FireSim.fir'),'--annotation-file',str(d/'FireSim.anno.json'),'--compile-baseline',
             '--platform-config',p,'--output-dir',str(w/'candidate'),'--nic-mode=normal','--output-filename-base','FireSim-generated']
        rows.append(dict(index=len(rows),case=dict(target=t,platform=b,settings=settings),kind=stage,profile=p,argv=cmd,
                         input_dir=str(d),work=str(w),timeout=7200,labels=labels))
    frontends=deepcopy(probes)
    for t,v in frontends.items():
        d=RUN/'inputs'/t
        v['directory']=str(d)
        v['command'][6]=str(d)
        if 'Vexii' not in t:
            v['configs'].insert(0,'configmatrix.'+('WithTetheredTestClock' if 'Tethered' in t else 'WithChipLikeTestClock'))
            v['command'][3]=str(HERE/'classes')+':'+v['command'][3]
            v['command'][-1]=','.join(v['configs'])
        add(t,'f2',d,DEFAULTS|dict(asserts='WithSynthAsserts',ram='WithMultiCycleRamModels'),[],'frontend')
    sources_by_name=sources()
    for short,b in pairs.items():
        t,=[t for t in sources_by_name if t.split('.')[-1]==short+'Config']
        d=HERE/'inputs'/t
        v=read(d/'result.json')
        assert v['platform']==b and v['target']==t and Path(v['source'])==sources_by_name[t]
        assert len(v['labels'])==len(set(v['labels']))==10
        inputs[t]=dict(directory=str(d),receipt=matrix.digest(d/'result.json'),**v)
        mem,regions=capacity(read(d/'FireSim.anno.json'))
        assert regions and 0<mem<=HOST_GIB[b]<<30
        timing='FCFS16GBQuadRank' if 'Virgo' in t else 'FRFCFS16GBQuadRank' if 'Ara' in t or 'SPI' in t else 'LBP32R32W'
        for counter in ('WithAutoCounter','WithAutoCounterPrintf'):
            add(t,b,d,DEFAULTS|dict(memory=timing,counter=counter,prints='WithPrintfSynthesis'),v['labels'],'counter')
    assert len(rows)==28 and Counter(r['case']['platform'] for r in rows if r['kind']=='counter')=={b:4 for b in pairs.values()}
    return dict(inputs=inputs,frontends=frontends,tests=rows,compiler_sha256=matrix.digest(compiler),
                frontend_sha256=read(G/'manifest.json')['frontend_sha256'],clock=read(HERE/'clock.json'),history=matrix.digest(HERE/'history.jsonl'))
if __name__=='__main__':
    assert not RUN.exists()
    data=plan()
    write(HERE/'manifest.json',data)
    with open(HERE/'matrix.csv','w',newline='') as out:
        w=csv.writer(out)
        w.writerow(['index','stage','target','platform','profile','event_count','change'])
        for r in data['tests']:
            t=r['case']['target']
            w.writerow([r['index'],r['kind'],t,r['case']['platform'],r['profile'],len(r['labels']),
                       'writable sbt cache' if 'Vexii' in t else '500 MHz tile clock' if r['kind']=='frontend' else
                       'connected chiplets with TLFIFOFixer events' if 'MultiSim' in t else 'TLFIFOFixer events'])
    print(len(data['tests']))
