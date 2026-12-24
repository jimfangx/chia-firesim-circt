"""Check matched groups, publish readable commands and summarize evidence."""
from generate import *
import csv
from audit_history import input_pair,key
summary=read(OUT/'summary.json')
coverage=read(OUT/'coverage.json')
inventory=read(OUT/'inventory-coverage.json')
audit=read(OUT/'dedup-audit.json')
assert matrix.digest(OUT/'cases.jsonl')==summary['manifest_sha256']==audit['manifest_sha256']
assert not (audit['duplicate_rows'] or audit['pending_plan_overlaps'] or audit['parse_errors'] or audit['unparsed_platform_profiles'])
rows=list(lines(OUT/'cases.jsonl'))
groups=defaultdict(list)
bytarget=defaultdict(Counter)
recipes=set()
for r in rows:
 c=r['case']
 groups[r['group_start']].append(r)
 bytarget[c['target']][c['platform']]+=1
 recipes.add(key(c['target'],c['platform'],c['settings'],set(),True))
assert len(recipes)==len(rows)
for start,g in groups.items():
 assert len(g)>=2 and start==g[0]['next_batch_index']
 assert len({r['case']['platform'] for r in g})==len(g)
 assert len({(r['case']['target'],options(r['case']),input_pair(r['prerequisite_evidence']['input_sha256'])) for r in g})==1
queues={}
for d in [MAIN,*MAIN.glob('next-batch-*')]:
 if d==OUT:continue
 for p in d.glob('*.jsonl'):
  if p.name=='history.jsonl':continue
  cases=[r['case'] for r in lines(p) if isinstance(r,dict) and 'case' in r]
  if not cases:continue
  assert all(key(c['target'],c['platform'],c['settings'],set(),True) not in recipes for c in cases),p
  queues[str(p.relative_to(MAIN))]=len(cases)
new=set(bytarget)-set.union(*(set(v) for v in coverage['tested_targets'].values()))
matches=Counter(len(g) for g in groups.values())
write(OUT/'group-checks.json',dict(queues=queues,groups_by_size=matches,manifest_sha256=summary['manifest_sha256'],new_to_six_batches=sorted(new)))
with (OUT/'matrix.csv').open('w') as f:
 w=csv.writer(f)
 w.writerow(['index','group_start','focus','stage','target','platform','extra_flags','timing_reference_board',*LEVELS,'FASED_models','estimate_seconds','profile'])
 for r in rows:
  c=r['case']
  w.writerow([r['next_batch_index'],r['group_start'],r['focus'],r['batch_stage'],c['target'],c['platform'],' '.join(r['platform_flags']),r['baseline_board'],*[c['settings'][k] for k in LEVELS],r['audit']['fased_models'],r['estimate_seconds'],r['effective_profile']])
flags=Counter(x for r in rows for x in r['platform_flags'])
gaps={t for t in bytarget if FOCUS[t.split('.')[-1]]=='compiler_gaps'}
assert len(gaps)==5 and gaps<=set(inventory['without_evidence'])
assert all(set(bytarget[t])=={'u250','f2'} for t in gaps)
assert all(set(('fcfs','frfcfs','latency_pipe'))<={timing_model(r['case']['settings']['memory']) for r in rows if r['case']['platform']==b} for b in BOARDS)
with (OUT/'README.md').open('w') as f:
 def emit(s=''):print(s,file=f)
 emit('# FireSim CIRCT platform comparison')
 emit()
 emit(f"{len(rows)} planned compiler runs cover {len(bytarget)} targets and {len(groups)} groups. Each group uses identical FIRRTL and annotation hashes and FireSim settings on at least two boards. {matches[10]} groups span all ten. The first row index identifies the group in [matrix.csv](matrix.csv). The compiler and commands are pinned in [cases.jsonl](cases.jsonl).")
 emit()
 emit('## Priority checks')
 emit()
 emit('- Start with F2 and U250 probes of four Radiance configurations and FireSimLargeBoomSV39CospikeConfig. The November baseline failed during LowerTypes or top shell construction. The fresh profiles use latency pipe and synthesized assertions.')
 emit(f"- Run {summary['rows_by_platform']['vitis']} Vitis cases, including trace generators, multiple UARTs, chiplets and multi-channel memory. The {flags['--control-address-bits=13']} OctoChannel Vitis cases set 13 control address bits and check the AXI-Lite and clock converter widths.")
 emit(f"- Use explicit host ID reuse in {flags['--host-memory-id-reuse=2,7']} VCU118 cases. Validate internal, indexed and physical IDs on read and write channels. The master IDs are indexed to two bits with a limit of seven outstanding requests per ID.")
 emit('- Exercise FCFS, FRFCFS and latency pipe on every platform. The runner checks generated products, scheduler and LLC structure, driver maps and applicable debug labels. Matching groups support comparison of compiler success and audits. They do not prove functional equivalence.')
 emit()
 emit(f"The [history audit](dedup-audit.json) scanned {sum(audit['files_scanned'].values()):,} nonempty files. It found zero duplicate cases or pending overlaps. Independent [group checks](group-checks.json) include {len(queues)} earlier queue and replay files. {len(new)} target names are new to the six December batch results.")
 emit()
 emit(f"The conservative serial estimate is {summary['estimated_serial_seconds']/3600:.1f} hours in a resumable 48-hour window. Missing board timings use U250 as a proxy. The five compiler probes use planning estimates of 1,000 seconds per Radiance run and 200 per Cospike run before allowances. The plan deliberately includes cases without prior successes.")
 emit()
 emit('## Historical evidence')
 emit()
 emit(f"Snapshot at {coverage['as_of_utc']} UTC. The six December queues include multiple compiler revisions. Each original index counts once. Alternate settings include two Vitis width changes and two VCU118 ID reuse changes. [Coverage detail](coverage.json) separates replays, variants, capacity exclusions and pending work.")
 emit()
 emit('| Platform | Passed directly | Passed on replay | Changed settings | Target names with success | Next batch |')
 emit('|---|---:|---:|---:|---:|---:|')
 for b in BOARDS:
  v=Counter(coverage['platforms'][b])
  emit(f"| {b} | {v['original']} | {v['replay']} | {v['variant']} | {len(coverage['tested_targets'][b])} | {summary['rows_by_platform'][b]} |")
 emit()
 emit(f"The separate [source inventory](inventory-coverage.json) counts exact names from the November snapshot. It combines successful direct baseline and other archived row receipts with the representative queue and December results. Of {inventory['source_candidates']} candidates, at least {inventory['any_board']} have evidence on one or more boards, {inventory['all_six_requested']} on all six originally requested boards and {inventory['all_boards']} on all ten. This is a lower bound. Candidates still need eligibility review. Adapted configurations can differ by board.")
 emit()
 emit('Compiler coverage does not establish runtime behavior, timing closure or FPGA operation. Vitis does not support the SimpleNIC incoming host stream. Physical memory capacity also limits which targets fit.')
 emit()
 emit('## Cases by target')
 emit()
 emit('| Target | '+' | '.join(BOARDS)+' |')
 emit('|---|'+'---:|'*len(BOARDS))
 for t,v in sorted(bytarget.items()):emit('| '+t+' | '+' | '.join(str(v.get(b,'–')) for b in BOARDS)+' |')
 emit()
 emit('A dash means no test scheduled for that combination. Run `python3 run_batch.py --check` for preflight and `python3 run_batch.py` to start or resume.')
print(len(rows),len(groups),matches,flags,len(new),len(queues))
