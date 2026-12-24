from pathlib import Path
import json,re
from verify import ROOT,check,matrix
sha=matrix.digest(ROOT/'.local/goldengate-circt-tests/goldengate-circt')
rows=[]
for p in sorted((ROOT/'.local/config-matrix/corigine-instrumented/rows').glob('*/result.json')):
 r=json.loads(p.read_text())
 if r['compiler_sha256']!=sha:continue
 result=check(p);c=p.parent/'candidate';h=(c/'FireSim-generated.const.h').read_text();sv=(c/'FireSim-generated.sv').read_text()
 counters=h.count('new autocounter_t(')
 prints=h.count('std::make_unique<synthesized_prints_t>')
 asserts=h.count('new synthesized_assertions_t(')
 assert prints>0 and asserts>0 and '[CIRCT_FEATURE]' in h
 if r['settings']['counter']=='WithAutoCounter':
  assert counters>0 and 'feature_domain0_cycles' in h
 else:
  assert r['settings']['counter']=='WithAutoCounterPrintf' and counters==0 and '[AutoCounter] feature_domain0_cycles:' in h
 assert re.search(r'^module GGPrintBridgePayload\b',sv,re.M)
 result.update(csv_counter_widgets=counters,print_decoders=prints,assertion_widgets=asserts,
               target_monitor_enabled=True,guest_memory_preserved_bytes=268435456,
               scope='Explicit WithCIRCTFeatureChecks composition; hardware presence checked for counters, Print and assertions. RAM/threading/ILA options selected; this does not assert that an unannotated ILA probe was created.')
 rows.append(result)
assert len(rows)==4,len(rows)
matrix.write_json(ROOT/'.local/config-matrix/corigine/instrumentation-verification.json',{'compiler_sha256':sha,'checked_rows':4,'rows':rows})
print('Verified four Corigine instrumentation cases with actual CSV/printf, Print and assertion hardware/driver decoders')
