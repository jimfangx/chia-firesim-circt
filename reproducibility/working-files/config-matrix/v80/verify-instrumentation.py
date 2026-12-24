from pathlib import Path
import json,re
from verify import ROOT,check,matrix,module
sha=matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt');rows=[]
for p in sorted((ROOT/'.local/config-matrix/v80-native/rows').glob('*/result.json')):
 r=json.loads(p.read_text())
 if r['compiler_sha256']!=sha or not r['settings']['counter']:continue
 x=check(p);c=p.parent/'candidate';h=(c/'FireSim-generated.const.h').read_text();sv=(c/'FireSim-generated.sv').read_text()
 assert x['allocated_bytes']==1<<34 and x['guest_address_bits']==35
 counters=h.count('new autocounter_t(');prints=h.count('std::make_unique<synthesized_prints_t>');assertions=h.count('new synthesized_assertions_t(')
 assert prints and assertions and '[CIRCT_FEATURE]' in h
 if r['settings']['counter']=='WithAutoCounter':assert counters and 'feature_domain0_cycles' in h
 else:assert r['settings']['counter']=='WithAutoCounterPrintf' and not counters and '[AutoCounter] feature_domain0_cycles:' in h
 assert re.search(r'^module GGPrintBridgePayload\b',sv,re.M)
 x.update(counter_mode=r['settings']['counter'],csv_widgets=counters,print_decoders=prints,assertion_widgets=assertions,
          note='Actual counter/Print/assertion hardware and driver content checked. RAM/threading/ILA flags selected; ILA probe creation is not claimed for unannotated targets.')
 rows.append(x)
assert len(rows)==4,len(rows)
matrix.write_json(ROOT/'.local/config-matrix/v80/instrumentation-verification.json',{'compiler_sha256':sha,'checked_rows':4,'rows':rows})
print('All four stock16GiB V80 instrumentation cases verified')
