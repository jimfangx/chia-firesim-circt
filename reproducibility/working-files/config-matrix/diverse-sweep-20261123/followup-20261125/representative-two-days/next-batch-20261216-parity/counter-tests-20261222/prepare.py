from common import *
import subprocess
from hardware_fidelity import MODULE, INSTANCE
pairs=dict(FireSimSmallSystem='u250',LargeSPIFlashROMRocket='corigin',V4096Ara2LaneShuttle='u250',
           VirgoHopper='vcu118',VirgoFlash='f2',RadianceClusterSyn='u200',RadianceClusterSmem16K='u280',
           Radiance4CFP16ClusterSyn='corigin',FireSimLargeBoomSV39Cospike='u200',MultiSimLLCChipletRocket='vcu118',
           MultiSimSymmetricChipletRocket='f2',MultiSimMultiLinkSymmetricChipletRocket='u280')
def graph(f):
    graph=defaultdict(list)
    result=subprocess.check_output(['rg','--no-config','--no-filename','--no-line-number','^  (ext)?module |^ +inst ',str(f)],text=True)
    for l in result.splitlines():
        if m:=MODULE.match(l):current=m[2]
        elif m:=INSTANCE.match(l):graph[current].append(m[2])
        else:raise ValueError(l[:120])
    seen=set()
    queue=['FireSim']
    while queue:
        root=queue.pop()
        if root in seen:continue
        seen.add(root)
        queue.extend(graph[root])
    assert 'TLFIFOFixer' in seen
    return len(seen)

def overlay(t,d):
    target=HERE/'inputs'/t
    target.mkdir(parents=True,exist_ok=True)
    receipt=read(d/'result.json')
    assert receipt['target']==t and receipt['status']=='elaborated'
    for n,h in receipt['products'].items():assert matrix.digest(d/n)==h,(d,n)
    src=d/'FireSim.fir'
    size=graph(src)
    ann=read(d/'FireSim.anno.json')
    prefix='~FireSim|TLFIFOFixer'
    assert not any(a['class'].endswith('AutoCounterCoverModuleFirrtlAnnotation') for a in ann)
    selected=[m for m in ann if m['class'].endswith('.AutoCounterFirrtlAnnotation') and m['target'].startswith(prefix+'>')]
    assert selected and all(m['coverGenerated'] for m in selected)
    labels=[]
    for m in selected:
        m['label']='SelectedFIFO_'+m['target'].split('>')[1].strip('_')
        labels.append(m['label'])
    assert len(set(labels))==len(labels)
    ann.append(dict(target=prefix,**{'class':'midas.targetutils.AutoCounterCoverModuleFirrtlAnnotation'}))
    write(target/'FireSim.anno.json',ann)
    with src.open('rb') as f, (target/'FireSim.fir').open('wb') as out:
        head=f.read((d/'FireSim.anno.json').stat().st_size*2+500000)
        i=head.index(b':%[[')+3
        original,end=json.JSONDecoder().raw_decode(head[i:].decode('utf-8',errors='replace'))
        assert original==read(d/'FireSim.anno.json')
        end=i+len(head[i:].decode('utf-8',errors='replace')[:end].encode())
        assert head[end:end+1]==b']'
        out.write(head[:i]+json.dumps(ann,separators=(',',':')).encode())
        f.seek(end)
        shutil.copyfileobj(f,out,1024*1024)
    data=dict(target=t,source=str(d),source_receipt=matrix.digest(d/'result.json'),labels=labels,reachable_modules=size,
              products={n:matrix.digest(target/n) for n in ['FireSim.fir','FireSim.anno.json']},platform=pairs[t.split('.')[-1][:-6]])
    write(target/'result.json',data)
    return data
if __name__=='__main__':
    for t,d in sources().items():
        if t.split('.')[-1][:-6] in pairs:
            print(t,flush=True)
            overlay(t,d)
