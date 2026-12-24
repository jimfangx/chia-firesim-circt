import sys, json, time
from pathlib import Path
import run_batch as rb
from generate import OUT
from replay.fast_scan import architecture
rb.audit_outputs.__globals__['architecture']=architecture
run=next((OUT/'replay').glob('9e27*/'))
rows=list(rb.lines(OUT/'cases.jsonl'))
results={e['index']:e['audit'] for e in rb.lines(run/'ledger.jsonl') if e['event']=='terminal'}
for index in [48,114,105,663]:
    start=time.monotonic()
    work=run/f'case-{index:05d}'
    audit=rb.audit_case(rows[index],work/'candidate')
    if index in results: assert results[index] == audit
    (work/'independent-audit.json').write_text(json.dumps(audit,indent=2))
    print(index,round(time.monotonic()-start,2),audit['debug_widgets'],'equal' if index in results else 'pending')
