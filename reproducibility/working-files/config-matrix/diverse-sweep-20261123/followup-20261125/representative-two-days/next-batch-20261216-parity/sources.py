from generate import *
from audit_history import input_pair

def sources():
    caps=read(OUT/'capabilities.json')
    records=read(OUT/'inventory.json')
    pins={}
    seen=set()
    for d,record in sorted(records.items(), key=lambda p:(p[1]['folder']!=BASELINES, p[0])):
        t=record['target']
        if t not in caps: continue
        if t=='chipyard.UARTTSIRocketConfig' and record['folder']!='chipyard-adapter-platforms-20261122':continue
        path=Path(d)
        receipt=read(path/'result.json')
        boards={b:s for b,s in record['boards'].items() if (t,b) not in seen}
        if not boards:continue
        anno=read(path/'FireSim.anno.json')
        mem,regions=capacity(anno)
        labels=sorted(set(a['label'] for a in anno if a['class'].endswith('.AutoCounterFirrtlAnnotation') and not a.get('coverGenerated')))
        widgets=record['widgets']
        assert (t in NIC_TARGETS)==bool(widgets.get('SimpleNICBridgeModule'))
        item=pin(path,path.name+'-'+matrix.digest(path/'result.json')[:10])
        audit=dict(fased_models=len(regions),fased_regions=regions,counter_labels=labels,ctc_widgets=0,
                   nic_widgets=widgets.get('SimpleNICBridgeModule',0),blockdev_widgets=widgets.get('BlockDevBridgeModule',0),
                   debugrob_endpoints=[],host_id_reuse=None)
        for b,seconds in boards.items():
            if mem>HOST_GIB[b]<<30: continue
            pins[t,b]=dict(meta=item,bytes=mem,audit=audit,seconds=seconds,source=record['folder'])
            seen.add((t,b))
    # Use a pinned successful elaboration from a sibling platform to probe
    # previously missing lanes. Preserve the origin for timing and auditing.
    for t in sorted(caps):
        if FOCUS[t.split('.')[-1]]=='compiler_gaps':continue
        for b in BOARDS:
            if (t,b) in pins:continue
            peer=pins.get((t,'u250'))
            if not peer or peer['bytes']>HOST_GIB[b]<<30:continue
            assert b in ('vitis','f2') or platform_flags(t,b), (t,b)
            pins[t,b]=dict(peer,borrowed_from='u250')
    return pins

if __name__=='__main__':
    pins=sources()
    print(len(pins),sum(x['seconds'] for x in pins.values()))
    print(Counter(t for t,b in pins))
