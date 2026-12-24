from generate import *
import csv
summary=read(OUT/'summary.json')
rows=list(lines(OUT/'cases.jsonl'))
checks=read(OUT/'comparison-checks.json')
audit=read(OUT/'dedup-audit.json')
assert checks['manifest_sha256']==audit['manifest_sha256']==summary['manifest_sha256']
assert audit['duplicate_rows']==audit['pending_plan_overlaps']==0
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
    emit('# FireSim CIRCT test plan for December 16')
    emit()
    emit(f"**{len(rows):,} planned cases** cover {len(by_target)} targets and {summary['target_platform_pairs']} target and platform combinations. The serial estimate is {summary['estimated_serial_seconds']/3600:.1f} hours with a resumable 48-hour window. Each estimate includes a 22% allowance over the slower of the recorded platform baseline and the median for that design, plus four seconds. These estimates can miss expensive debug transformations.")
    emit()
    emit(f"The batch uses the compiler that passed the December 13 failure replays after fixes to AutoCounter child outputs and thread inlining with DontTouch. Of the {len(by_target)} target names, {len(checks['new_target_names'])} are new to the {len(checks['prior_queues'])} earlier queue manifests. Four return for new counter and threading combinations. Earlier baseline compilations exist for every selected target and board pair.")
    emit()
    emit('The new targets include TripleChiplet, ClusteredRocket, QuadRocketSbusRingNoC, OctoChannelBenchmark with nine FASED models, and ten Constellation network tests. Every board exercises FCFS, FRFCFS and latency-pipe memory models.')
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
    emit('Read [matrix.csv](matrix.csv) for the full list. The `compare_to` column points to a case with the same input and platform. Only the setting in `changed_axis` differs.')
    emit()
    emit(f"- Each of the {checks['counter_groups']} counter groups contains six cases. Four switch CSV counters and model threading independently with print synthesis off. Two compare CSV and printf counters with print synthesis and threading on.")
    emit(f"- {checks['llc_on_off_groups']} comparisons toggle the 4 MB last-level cache. Another {checks['banked_groups']} switch between banked and unbanked caches of the same size. The timing model and DRAM geometry stay fixed.")
    emit(f"- {summary['stages']['single_change']} additional comparisons isolate assertion synthesis, RAM modeling or threading. The last case adds a previously uncovered interaction on Sodor.")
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
    emit('The [summary](summary.json) lists 28 omitted combinations. For 22, the inventory lacks a successful baseline within host memory capacity. For six, the available settings were already tested. The selected inputs have no ILA probes or NIC widgets, so ILA depth and NIC modes are outside this batch.')
    emit()
    emit('## Validation and scope')
    emit()
    emit(f"The [deduplication audit](dedup-audit.json) scanned {sum(audit['files_scanned'].values()):,} files and recorded three empty files separately. It found no duplicate recipes, pending overlaps or parse errors. The scan includes historical failures, normalizes aliases and implicit printf activation, and ignores settings for absent features. It also checks identical FIR and annotation hashes across target names. The [comparison checks](comparison-checks.json) list the prior queues and the returning targets.")
    emit()
    emit('[cases.jsonl](cases.jsonl) pins per-case inputs, commands, compiler digest, and expected bridge and memory details.')
    emit()
    emit('The runner checks generated products and FASED regions, the reachable memory scheduler, LLC bank structure and driver map when requested, selected counter labels, BlockDev collateral, and the Vitis shim where applicable. It records debug widget counts. It does not verify runtime timing, FPGA behavior, or equivalence to the Scala implementation.')
    emit()
    emit('From this directory, `python3 verify_plan.py` checks matched groups and past queues. The command `python3 run_batch.py --check` validates the pinned plan. Running `python3 run_batch.py` starts or resumes the compiler cases. The append-only ledger goes to `run/ledger.jsonl`.')
