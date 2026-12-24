"""Find direct compiler commands even in standalone receipts without target names."""
from generate import *
from audit_history import key,input_pair,flag,profile_case,SOURCE_PATTERNS,fnmatch
dest=OUT/'targeted'
ids=set(read(dest/'selection.json')['indices'])
inputs=defaultdict(set)
targets=set()
selected={}
for r in lines(OUT/'cases.jsonl'):
    i=r['next_batch_index']
    if i not in ids:continue
    c=r['case']
    t=c['target']
    inputs[input_pair(r['prerequisite_evidence']['input_sha256'])].add(t)
    targets.add(t)
    selected[key(t,c['platform'],c['settings'],set(),True)]=i

@cache
def match(path):
    d=path.parent
    r=d/'result.json'
    if r.is_file():
        data=read(r)
        found=inputs.get(input_pair(data.get('products')),set())
        if data.get('target') in targets:return found|{data['target']}
        if found:return found
    if not path.is_file() or not (d/'FireSim.anno.json').is_file():return set()
    return inputs.get((matrix.digest(path),matrix.digest(d/'FireSim.anno.json')),set())

hits=set()
overlaps=set()
unparsed=set()
errors=[]
def visit(node,source,t=None):
    if isinstance(node,list):
        for v in node:
            if isinstance(v,(list,dict)):visit(v,source,t)
    elif isinstance(node,dict):
        if isinstance(node.get('target'),str):t=node['target']
        for name,v in node.items():
            if isinstance(v,list) and '--platform-config' in v and all(isinstance(item,str) for item in v):
                if not ('returncode' in node or 'status' in node or 'seconds' in node or 'products' in node):continue
                matches={t} if t in targets else set()
                for a in v:
                    if a.endswith('/FireSim.fir'):matches=matches|match(Path(a))
                if source=='library-cluster-investigation-20261120/repaired-results.json':
                    matches=matches|{'freechips.rocketchip.system.ClusterConfig'}
                profile=flag(v,'--platform-config')
                detail=profile_case(profile,v)
                for target in matches:
                    if not detail or not detail[0]:
                        unparsed.add((target,profile,source))
                        continue
                    board,s=detail
                    k=key(target,board,s,set(),True)
                    hits.add((target,board,profile,source))
                    if k in selected:overlaps.add((selected[k],source))
            elif isinstance(v,(list,dict)):visit(v,source,t)
scanned=0
for folder,dirs,files in os.walk(LOCAL):
    d=Path(folder)
    dirs[:]=[n for n in dirs if n not in ('.git','__pycache__','candidate','classes','target','inputs','blackboxes','sdk') and d/n!=OUT]
    for name in files:
        if not name.endswith('.json') or name.startswith(('post-','FireSim','pre-')):continue
        if any(fnmatch(name,p) for p in SOURCE_PATTERNS):continue
        path=d/name
        try:
            data=path.read_bytes()
            scanned+=1
            if b'--platform-config' in data:visit(json.loads(data),str(path.relative_to(LOCAL)))
        except (OSError,ValueError) as e:errors.append([str(path),str(e)])
write(dest/'standalone-audit.json',dict(files=scanned,matches=sorted(hits),overlaps=sorted(overlaps),unparsed=sorted(unparsed),errors=errors))
print(scanned,len(hits),sorted(overlaps),len(unparsed),len(errors))
