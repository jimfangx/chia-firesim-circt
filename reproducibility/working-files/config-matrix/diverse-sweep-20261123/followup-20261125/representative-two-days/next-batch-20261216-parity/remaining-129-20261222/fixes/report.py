"""Join the immutable 129-case ledger to verified retries, one row per gap."""
from retry import *
from functools import lru_cache
import re

boards=['u200','u250','u280','vcu118','corigin','f2']
with GAPS.with_name('matrix.csv').open() as f:
    prior={x['target']:{b:x[b] for b in boards} for x in csv.DictReader(f)}
missing={(t,b) for t in prior for b in boards if prior[t][b]!='pass'}
rows=data['tests']
require(len(rows)==len(missing)==129 and missing=={(x['case']['target'],x['case']['platform']) for x in rows},'gap set changed')
digest=matrix.digest(HERE/'manifest.json')
terminal=[x for x in lines(RUN/'ledger.jsonl') if x['event'] in ('terminal','blocked')]
original={x['index']:x for x in terminal}
require(len(original)==len(terminal)==len(rows) and all(x['manifest_sha256']==digest for x in terminal),'incomplete or changed ledger')
corrections={32:'Host ID reuse 2,7 for VCU118',95:'CVA6 8 GiB contract',96:'CVA6 4 GiB contract'}
corrections.update({i:'Compiled Vexii generator with local Scala compatibility changes' for i in range(75,81)})
corrections.update({i:'Instrument clone prototypes and order hart traces' for i in (127,128)})
require(set(corrections)=={i for i,x in original.items() if x['status']!='audited'},'failure set changed')
sha=lru_cache(None)(matrix.digest)
checked=lru_cache(None)(inspect_inputs)
report=[]
for i,row in enumerate(rows):
    orig=original[i]
    t,b=[row['case'][k] for k in ['target','platform']]
    require(orig['case']==row['case'] and row['index']==i,(i,t,b))
    r=orig
    receipt=RUN/'ledger.jsonl'
    if i in corrections:
        receipt=D/('ordered' if i==127 or (i==128 and (D/'ordered/test-128/result.json').exists()) else '.')/('test-%03d'%i)/'result.json'
        r=read(receipt) if receipt.exists() else {'status':'pending'}
    status=r['status']
    traces=''
    if status=='audited':
        c=r['compiler']
        cmd=c['command']
        src=Path(cmd[1]).parent
        products=r['audit']['products']
        require(r['case']==row['case'] and r['index']==i and c['returncode']==0 and not c['timeout'],i)
        require(r['audit']['profile']==row['profile'] and 'FireSim-generated.sv' in products,i)
        require(sha(Path(cmd[0]))==r.get('compiler_sha256',data['compiler_sha256']),i)
        require(sha(src/'result.json')==r.get('receipt',r.get('frontend_receipt_sha256')),(i,src))
        require(r['actual_bytes']<=row['available_bytes'] and row['requested_bytes'] in (None,r['actual_bytes']),i)
        if i in corrections:
            dest=Path(cmd[5])
            require(dest==receipt.parent/'candidate' and checked(src,t)[0]==r['actual_bytes'],i)
            for name,h in products.items():
                require(sha(dest/name)==h,(i,name))
            extracted=read(dest/'post-bridge-extraction-all.json')
            widgets=Counter(x['widgetClass'].split('.')[-1] for x in extracted if x.get('widgetClass'))
            traces=widgets['TracerVBridgeModule']
            require(traces==(64 if i>=127 else 8 if i==32 else 1) and widgets['UARTBridgeModule'] and widgets['TSIBridgeModule'] and widgets['FASEDMemoryTimingModel'],(i,widgets))
            if i==32:
                require('--host-memory-id-reuse=2,7' in cmd and widgets['FASEDMemoryTimingModel']==4,i)
            if i>=127 or 75<=i<=80:
                require(src.resolve()==D/'direct'/row['dependency'],(i,src))
                comparison=read(D/'current-source'/row['dependency']/'comparison.json')
                require(all(comparison[k] for k in ['hardware','annotations','regions']),i)
            if i>=127:
                fir=(src/'FireSim.fir').read_text()
                for key,prefix in [('trace','traceNodesIn'),('clock','nodeIn')]:
                    links=re.findall(r'connect tio.traces.\x60(\d+)\x60\.'+key+', '+prefix+r'(_\d+)?(?:\.clock)? ',fir)
                    require(links==[(str(h),'_'+str(h) if h else '') for h in range(64)],(i,key))
                del fir
        prior[t][b]='pass'
    report.append(dict(index=i,target=t,platform=b,profile=row['profile'],group=row['kind'],original_status=orig['status'],
        status=status,original_adaptation=row['change'],correction=corrections.get(i,''),actual_bytes=r.get('actual_bytes'),
        checked_retry_trace_count=traces,receipt=str(receipt.relative_to(HERE)),compiler_sha256=r.get('compiler_sha256',data['compiler_sha256'] if 'compiler' in r else ''),
        sv_sha256=r.get('audit',{}).get('products',{}).get('FireSim-generated.sv','')))
counts=Counter(x['status'] for x in report)
board_counts={b:sum(r[b]=='pass' for r in prior.values()) for b in boards}
summary=dict(original=Counter(x['original_status'] for x in report),latest=counts,
    retries=Counter(x['status'] for x in report if x['correction']),by_platform=board_counts,targets=len(prior),
    all_six=sum(all(v=='pass' for v in r.values()) for r in prior.values()),pairs=sum(board_counts.values()),
    possible=len(prior)*len(boards),manifest_sha256=digest,
    scope='Historical transform audits plus adapted targets, including smoke tests. One qualifying profile per target and board suffices. No FPGA fit or runtime claim.')
save_csv(D/'results.csv',report)
save_csv(D/'coverage.csv',[dict(target=t,**r) for t,r in prior.items()])
write(D/'summary.json',summary)
print(summary)
