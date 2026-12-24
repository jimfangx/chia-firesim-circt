from generate import *
import csv
summary=read(OUT/'summary.json')
rows=list(lines(OUT/'cases.jsonl'))
assert matrix.digest(OUT/'cases.jsonl')==summary['manifest_sha256']
by_target=defaultdict(Counter)
for row in rows:
    c=row['case']
    by_target[c['target']][c['platform']]+=1
with (OUT/'matrix.csv').open('w') as stream:
    w=csv.writer(stream)
    w.writerow(['index','stage','compare_to','changed_axis','target','platform',*LEVELS,'FASED models','BlockDev widgets','NIC widgets','estimate (seconds)','profile'])
    for r in rows:
        c=r['case']
        w.writerow([r['next_batch_index'],r['batch_stage'],r.get('compare_to',''),r.get('changed_axis',''),
                    c['target'],c['platform'],*[c['settings'][a] for a in LEVELS],r['audit']['fased_models'],
                    r['audit']['blockdev_widgets'],r['audit']['nic_widgets'],r['estimate_seconds'],r['effective_profile']])
with (OUT/'README.md').open('w') as f:
    def emit(s=''):print(s,file=f)
    emit('# FireSim CIRCT test plan for December 13')
    emit()
    emit(f"**{len(rows):,} planned cases** cover {len(by_target)} targets and {summary['target_platform_pairs']} target and platform combinations. The serial estimate is {summary['estimated_serial_seconds']/3600:.1f} hours with a resumable 48-hour window. Each estimate includes a 22% allowance over the slower of the recorded platform baseline and the median for that design, plus four seconds. These estimates can miss expensive debug transformations.")
    emit()
    emit('The compiler is pinned to the build with the FAME assertion and printf dependency fix. The first stage stresses external modules, clocks, bridges, and memory configurations. Later stages isolate individual changes and fill gaps in two- and three-option coverage.')
    emit()
    emit('## Execution order')
    emit()
    emit('| Stage | Case indexes | Cases | Serial hours |')
    emit('|---|---|---:|---:|')
    for s in dict.fromkeys(r['batch_stage'] for r in rows):
        lane=[r for r in rows if r['batch_stage']==s]
        a,b=lane[0]['next_batch_index'],lane[-1]['next_batch_index']
        emit(f"| {s} | {a}–{b} | {len(lane)} | {sum(r['estimate_seconds'] for r in lane)/3600:.1f} |")
    emit()
    emit('Read [matrix.csv](matrix.csv) for the full list. Each control references the stress case it changes in `compare_to`. The 188 scheduler controls hold DRAM size, ranks and LLC fixed. All ten LargeNVDLA platform runs have an assertion-off comparison. The NIC controls switch normal and loopback operation. Counter controls compare hardware counters with printf counters while keeping printf synthesis enabled.')
    emit()
    emit('## Cases by target and platform')
    emit()
    boards=list(BOARDS)
    emit('| Target | '+' | '.join(boards)+' | Total |')
    emit('|---|'+'---:|'*(len(boards)+1))
    for t,c in sorted(by_target.items()):
        emit('| '+t+' | '+' | '.join(str(c.get(b,'–')) for b in boards)+f' | {sum(c.values())} |')
    emit('| **Total** | '+' | '.join(str(summary['rows_by_platform'][b]) for b in boards)+f' | **{len(rows)}** |')
    emit()
    emit('A dash marks a missing successful baseline for that target and board in the selected inventory or an input above host capacity. The 17 gaps are listed in [summary.json](summary.json). Their eligibility is not inferred from this plan. ChipLikeClockingRocket shared inputs with the excluded RocketConfig. No selected input had ILA probes, so depth settings were omitted.')
    emit()
    emit('## Validation and scope')
    emit()
    emit('The planner excludes earlier successes, failures, and pending batch recipes. It checks identical FIR and annotation hashes across target names, normalizes aliases and implicit printf activation, and ignores settings for absent features. The [deduplication audit](dedup-audit.json) records the scan. [cases.jsonl](cases.jsonl) pins per-case inputs, commands, compiler digest, and expected bridge and memory details.')
    emit()
    emit('The runner checks generated products and FASED regions, the reachable memory scheduler and driver map when requested, selected counter labels, BlockDev and NIC collateral, and the Vitis shim where applicable. It records debug widget counts. It does not verify runtime timing, FPGA behavior, or equivalence to the Scala implementation.')
    emit()
    emit('From this directory, `python3 run_batch.py --check` validates the pinned plan. Running `python3 run_batch.py` starts or resumes the compiler cases. The append-only ledger goes to `run/ledger.jsonl`.')
