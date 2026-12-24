from generate import *
from audit_history import historical,input_pair
inputs=read(OUT/'inventory.json')
prior=read(OUT/'capabilities.json') if (OUT/'capabilities.json').exists() else {}
caps={}
known=defaultdict(set)
for path,v in inputs.items():
    t=v['target']
    if t.split('.')[-1] not in FOCUS: continue
    d=Path(path)
    if t in prior:
        caps[t]=prior[t]
        known[input_pair(read(d/'result.json')['products'])].add(t)
        continue
    anno=read(d/'FireSim.anno.json')
    labels={a['label'] for a in anno if a['class'].endswith('.AutoCounterFirrtlAnnotation') and not a.get('coverGenerated')}
    # Designs without FIRRTL memories cannot exercise RAM lowering.
    has_ram = any(x in (d/'FireSim.fir').read_bytes() for x in (b' smem ', b' cmem ', b' mem '))
    modes=dict(ram=has_ram,memory=bool(v['regions']),counter=bool(labels),prints=bool(v['flags'].get('SynthPrintfAnnotation')),
               threading=bool(v['flags'].get('FirrtlEnableModelMultiThreadingAnnotation')),
               ila=any('FpgaDebugAnnotation' in a['class'] for a in anno))
    assert caps.setdefault(t,modes)==modes,t
    known[input_pair(read(d/'result.json')['products'])].add(t)
print('Targets',len(caps),'missing',set(FOCUS)-{t.split('.')[-1] for t in caps},flush=True)
write(OUT/'capabilities.json',caps)
raw,used,planned,info=historical(set(caps),{t for t,c in caps.items() if not c['ila']},known)
write(OUT/'history-info.json',info)
print(info['key_counts'],info['parse_errors'],info['unparsed_platform_profiles'],flush=True)
with (OUT/'history.jsonl').open('w') as f:
 for k in sorted(used.keys()|planned.keys()):
    print(json.dumps([k,used.get(k),planned.get(k)]),file=f)
