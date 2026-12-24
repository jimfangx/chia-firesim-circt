from plan import *
def require(ok,msg):
    if not ok: raise ValueError(msg)
def body(f,ann):
    with f.open('rb') as s:
        head=s.read((f.parent/'FireSim.anno.json').stat().st_size*2+500000)
        prefix,rest=head.split(b':%[',1)
        encoded=rest.decode('utf-8',errors='replace')
        obj,end=json.JSONDecoder().raw_decode(encoded)
        require(ann==obj,'embedded annotation mismatch')
        h=hashlib.sha256(prefix+rest[len(encoded[:end].encode()):])
        for block in iter(lambda:s.read(1024*1024),b''):h.update(block)
        return h.hexdigest()
def check():
    require(__debug__,'run without -O')
    x=read(HERE/'manifest.json')
    require(x==plan(),'manifest changed')
    standalone=read(HERE/'standalone-audit.json')
    require(standalone['manifest']==matrix.digest(HERE/'manifest.json') and not any(standalone[k] for k in ['errors','unparsed','overlaps']),'history conflicts')
    require(matrix.digest(HERE/'ClockProbe.scala')==x['clock']['source'],'clock source')
    require(x['clock']['classes']=={p.name:matrix.digest(p) for p in (HERE/'classes/configmatrix').glob('*.class')},'clock classes')
    jar=Path(next(iter(probes.values()))['command'][3])
    require(matrix.digest(jar)==x['frontend_sha256'],'frontend jar')
    for t,v in x['frontends'].items():
        cmd=v['command']
        require(cmd[6]==v['directory'] and cmd[-1]==','.join(v['configs']) and cmd[-1].endswith(t),t)
    for t,v in x['inputs'].items():
        src,d=Path(v['source']),Path(v['directory'])
        require(matrix.digest(src/'result.json')==v['source_receipt'],t)
        for path,products in [(src,read(src/'result.json')['products']),(d,v['products'])]:
            for name,h in products.items():require(matrix.digest(path/name)==h,t+' '+name)
        a,b=[read(p/'FireSim.anno.json') for p in (src,d)]
        require(body(src/'FireSim.fir',a)==body(d/'FireSim.fir',b),t+' hardware changed')
        require(b.pop()==dict(target='~FireSim|TLFIFOFixer',**{'class':'midas.targetutils.AutoCounterCoverModuleFirrtlAnnotation'}),t)
        labels=[]
        for old,new in zip(a,b,strict=True):
            if old!=new:
                require(old['class'].endswith('AutoCounterFirrtlAnnotation') and old['coverGenerated'] and old['target'].startswith('~FireSim|TLFIFOFixer>') and old|dict(label=new['label'])==new,t)
                labels.append(new['label'])
        require(labels==v['labels'],t)
    print('Checked all',len(x['tests']),'cases and',len(x['inputs']),'hardware bodies, no duplicates',flush=True)
    return x
