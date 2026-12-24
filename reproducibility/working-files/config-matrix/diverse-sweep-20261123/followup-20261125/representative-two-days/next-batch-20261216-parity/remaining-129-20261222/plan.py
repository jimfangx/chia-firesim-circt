from common import *

probes={
'FlatChipTopChipLikeRocketConfig':('WithFlatDebug','Restore JTAG debug required by FlatChipTop and tie off JTAG'),
'MultiNoCConfig':('WithBusNames','Map reset_setter to control bus router 8'),
'TutorialNoCConfig':('WithBusNames','Map serial_tl client to system bus router 2'),
'TutorialStarterConfig':('WithTutorialCore','Populate the tutorial template with one Rocket core'),
'RadianceBaseConfig':('WithBaseCluster','Populate the template with two cores in one cluster'),
'RadianceNoCacheConfig':('WithExistingCoreInCluster','Wire the existing core to a cluster for barrier support'),
'RadianceNoCoalConfig':('WithExistingCoreInCluster','Wire the existing core to a cluster for barrier support'),
'FireSimRadianceClusterSynConfig':('With2GiB','Restore 2 GiB target memory for 32-bit addressing'),
'MultiLinkSymmetricChipletRocketConfig':('WithTwoLinksOff','Terminate standalone links 1 and 2 and retain TSI on 0'),
'SymmetricChipletRocketConfig':('WithOneLinkOff','Terminate standalone link 1 and retain TSI on 0'),
'RocketCoreChipletConfig':('WithOneLinkOff','Terminate standalone link 1 and retain TSI on 0'),
'VexiiRiscvConfig':(None,'Try locally cached sbt 1.8.2 instead of unavailable 1.10.0')}
def settings(t,b,stage,seen):
    base=DEFAULTS|dict(asserts='WithSynthAsserts',ram='WithMultiCycleRamModels')
    if stage=='memory':
        base=DEFAULTS|dict(memory='FRFCFS8GBQuadRank' if b=='corigin' else 'FCFS8GBQuadRank')
    for s in [base,base|dict(asserts='WithSynthAsserts'),base|dict(ram='WithMultiCycleRamModels'),base|dict(asserts='WithSynthAsserts',ram='WithMultiCycleRamModels')]+[base|dict(memory=m) for m in ['FCFS8GBQuadRank','FRFCFS8GBQuadRank','LBP32R32W','LBP32R32WLLC4MB']]:
        if all(key(n,b,s,set(),e) not in seen for n in [t,aliases.get((t,b),t)] for e in [False,True]):
            return s
    raise ValueError((t,b))
def check_clock(t,a):
    w={v['widgetClass'].split('.')[-1] for v in a if v.get('widgetClass')}
    required={'UARTBridgeModule','TracerVBridgeModule','FASEDMemoryTimingModel' if 'Tethered' in t else 'TSIBridgeModule'}
    require(required<=w,(t,required-w))
    return sorted(required)
def build():
    scan=read(HERE/'scan.json')
    require(not scan['parse_errors'] and not scan['unparsed_platform_profiles'] and scan['key_counts']['executed_raw'],scan)
    seen={(t,b,tuple(o),n) for (t,b,o,n),*v in lines(HERE/'history.jsonl')}
    adapters=read(HERE/'adapters.json')
    require(matrix.digest(HERE/'Adaptations.scala')==adapters['source'],'adapter source')
    require(adapters['classes']=={str(p.relative_to(HERE)):matrix.digest(p) for p in (HERE/'classes').rglob('*.class')},'adapter classes')
    with zipfile.ZipFile(FRONT['frontend']) as jar:classes=set(jar.namelist())
    require(matrix.digest(Path(FRONT['frontend']))==FRONT['frontend_sha256']==clock['frontend_sha256'],'frontend')
    require(matrix.digest(COMPILER)==clock['compiler_sha256']==old['compiler_sha256'],'compiler')
    require(os.access(COMPILER,os.X_OK) and os.access(FRONT['java'],os.X_OK),'tool unavailable')
    rows,inputs,frontends=[],{},{}
    pins=origins()
    prior={(x['case']['target'],x['case']['platform']):x['status'] for x in lines(G/'run/ledger.jsonl') if x['event']=='terminal'}
    order=['retest harness','adapted clock tested on F2 only','blocked at elaboration','over capacity']
    for r in sorted(gaps,key=lambda r:(order.index(r['reason']),'64Mega' in r['target'],r['target'],r['platform'])):
        t,b,reason=r['target'],r['platform'],r['reason']
        short=t.split('.')[-1]
        available=HOST_GIB[b]<<30
        size=None
        dep=None
        if reason in order[:2]:
            stage='clock'
            d=pins[t]
            if t not in inputs:
                size,regions=inspect_inputs(d,t)
                require(read(d/'result.json')['command']==clock['frontends'][t]['command'],t)
                required=check_clock(t,read(d/'FireSim.anno.json'))
                inputs[t]=dict(directory=str(d),receipt=matrix.digest(d/'result.json'),required=required,bytes=size)
            size=inputs[t]['bytes']
            require(size<=available,t)
            change='F2-tested 500 MHz tile clock with UART and TracerV checks'
        else:
            if reason=='over capacity':
                stage='memory'
                require(prior[t,b]=='capacity_rejection_verified' and old['inputs'][t]['bytes']==16<<30,t)
                size=available
                dep=t+'-'+b
                adapter='With%dGiB'%HOST_GIB[b]
                change='Reduce target DRAM from 16 GiB to %d GiB'%HOST_GIB[b]
                configs=[t]
            else:
                stage='frontend'
                dep=t
                adapter,change=probes[short]
                configs=old['frontends'][t]['configs'].copy()
                if adapter=='With2GiB':size=2<<30
            if adapter:configs.insert(0,'configmatrix.remaining.'+adapter)
            for c in configs:
                name=c.replace('.','/')+'.class'
                require(name in classes or 'classes/'+name in adapters['classes'],c)
            require(configs[-1]==t,t)
            d=RUN/'inputs'/dep
            cmd=[FRONT['java'],'-Xmx32G' if '64Mega' in t else '-Xmx16G','-cp',str(HERE/'classes')+':'+FRONT['frontend'],
                 'chipyard.Generator','--target-dir',str(d),'--name','FireSim','--top-module','firechip.chip.FireSim','--configs',','.join(configs)]
            spec=dict(command=cmd,directory=str(d),configs=configs,target=t,change=change,expected_bytes=size)
            if 'Vexii' in t:spec.update(sbt_boot='/home/ubuntu/.sbt/boot',sbt_version='1.8.2')
            require(frontends.setdefault(dep,spec)==spec,dep)
        s=settings(t,b,stage,seen)
        p=profile(b,s)
        require(ah.profile_case(p,[])==(b,s),p)
        work=RUN/('test-%03d'%len(rows))
        cmd=[str(COMPILER),str(d/'FireSim.fir'),'--annotation-file',str(d/'FireSim.anno.json'),'--output-dir',str(work/'candidate'),
             '--compile-baseline','--platform-config',p,'--nic-mode=normal','--output-filename-base','FireSim-generated']
        rows.append(dict(index=len(rows),case=dict(target=t,platform=b,settings=s),kind=stage,previous=reason,
                    input_dir=str(d),dependency=dep,change=change,profile=p,argv=cmd,work=str(work),
                    requested_bytes=size,available_bytes=available,timeout=21600 if '64Mega' in t else 7200))
    require(len(rows)==len({(r['case']['target'],r['case']['platform']) for r in rows})==129,'pair count')
    require(len(frontends)==54 and len(inputs)==3 and len(targets)==36,'frontend count')
    return dict(compiler_sha256=matrix.digest(COMPILER),frontend_sha256=FRONT['frontend_sha256'],adapters=adapters,
                gaps_sha256=matrix.digest(GAPS),history_sha256=matrix.digest(HERE/'history.jsonl'),tests=rows,frontends=frontends,inputs=inputs)
if __name__=='__main__':
    require(not RUN.exists(),'run exists')
    data=build()
    write(HERE/'manifest.json',data)
    save_csv(HERE/'matrix.csv',[dict(index=r['index'],stage=r['kind'],target=r['case']['target'],platform=r['case']['platform'],
              previous=r['previous'],change=r['change'],profile=r['profile'],frontend=r['dependency'] or 'pinned',
              target_MiB=r['requested_bytes']>>20 if r['requested_bytes'] is not None else 'check at elaboration',
              capacity_MiB=r['available_bytes']>>20) for r in data['tests']])
    save_csv(HERE/'frontends.csv',[dict(id=k,target=v['target'],cases=sum(r['dependency']==k for r in data['tests']),
             change=v['change'],configs=','.join(v['configs'])) for k,v in data['frontends'].items()])
    print(Counter(r['kind'] for r in data['tests']))
