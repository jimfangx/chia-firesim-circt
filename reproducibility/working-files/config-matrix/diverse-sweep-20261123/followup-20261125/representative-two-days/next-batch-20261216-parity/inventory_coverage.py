"""Lower bounds from historical compiler receipts, independent of batch audits."""
from generate import *
candidates={t['name'] for t in read(LOCAL/'current-source-inventory-20261120/inventory.json')['targets'] if t['eligibility']=='candidate'}
coverage=read(OUT/'coverage.json')
boards={b:set(coverage['tested_targets'][b])&candidates for b in BOARDS}
for p in [*LOCAL.glob('*/rows/*/result.json'),*(MAIN/'failure-recovery-20261202').glob('virgo-*-result.json'),*(MAIN/'failure-recovery-20261202').glob('*/rows/*/result.json')]:
 r=read(p)
 if r.get('status')!='compiled' or r.get('returncode')!=0 or not r.get('products'):continue
 b=r.get('platform')
 if b in BOARDS and r.get('target') in candidates:boards[b].add(r['target'])
original=list(lines(MAIN/'cases.jsonl'))
for x in lines(MAIN/'run/ledger.jsonl'):
 if x.get('status')!='compiled' or x.get('returncode')!=0 or not x.get('products'):continue
 c=original[x['index']]['case']
 if c['target'] in candidates:boards[c['platform']].add(c['target'])
for x in lines(MAIN/'failure-recovery-20261202/pending-product-audit.jsonl'):
 if x['status']=='passed' and x['products'] and x['target'] in candidates:boards[x['platform']].add(x['target'])
seen=set.union(*boards.values())
allboards=set.intersection(*boards.values())
required=set.intersection(*(boards[b] for b in ('u200','u250','u280','corigin','vcu118','f2')))
print(len(candidates),len(seen),len(allboards),len(required),{b:len(v) for b,v in boards.items()})
print(sorted(candidates-seen)[:15])
write(OUT/'inventory-coverage.json',dict(source_candidates=len(candidates),any_board=len(seen),all_boards=len(allboards),
      all_six_requested=len(required),without_evidence=sorted(candidates-seen),receipts_by_board={b:sorted(v) for b,v in boards.items()}))
