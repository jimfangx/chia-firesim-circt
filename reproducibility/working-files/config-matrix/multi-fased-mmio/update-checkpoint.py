from pathlib import Path
import collections, datetime, hashlib, json

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-mmio'
status_path = root / '.local/config-matrix/status.json'
def load(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
v = load(work/'verification.json')
assert v['passed'] and not v['full_matrix_complete'] and not v['full_multiple_fased_supported']
d = load(status_path)
compiler = load(work/'compiler.json')
coverage_path = root/'.local/config-matrix/current-multi-fased-mmio-coverage/coverage.json'
coverage = load(coverage_path)
inventory = load(root/'.local/config-matrix/multi-tsi/catalog/inventory.json')
assert sha(inventory['frontend']) == inventory['frontend_sha256']
d['current_frontend'] = {'path':inventory['frontend'],'sha256':inventory['frontend_sha256'],'inventory':str(root/'.local/config-matrix/multi-tsi/catalog/inventory.json')}

assert coverage['compiler_sha256'] == compiler['sha256'] and coverage['counts'].get('invalid_evidence',0) == 0
now = datetime.datetime.now(datetime.timezone.utc).isoformat()
latest = d['latest_named_target_sweep']
assert latest['session_id'] == 43331 and latest['compiler_sha256'] == compiler['sha256']
processes = load(work/'sweep-processes.json')
live = {r['value']['session_id']:r['value'] for r in processes['processes'] if r['status']=='fulfilled'}
for survey in [latest]+list(d['historical_named_target_sweeps'].values()):
    counts = collections.Counter()
    for receipt in Path(survey['output']).glob('rows/*/result.json'):
        counts[load(receipt)['status']] += 1
    survey.update(counts_at_snapshot=dict(counts),rows_at_snapshot=sum(counts.values()),snapshot_utc=now)
    if survey['session_id'] in live:
        process = live[survey['session_id']]
        survey['live_verified_this_turn'] = 'exit_code' not in process
        survey['terminal_verified_this_turn'] = 'exit_code' in process
        survey['process_observed_utc'] = processes['observed_utc']
        if 'exit_code' in process:
            survey['terminal_exit_code'] = process['exit_code']
            survey['status'] = 'terminal; eligible failures retained and full matrix incomplete'
    elif survey['session_id'] == 70606:
        survey['live_verified_this_turn'] = False
        survey['terminal_verified_this_turn'] = False
        survey['terminal_status_scope'] = 'Terminal exit 1 was authoritatively recorded in the preceding checkpoint; not re-polled this turn.'
d.update(current_compiler=compiler['path'],current_compiler_sha256=compiler['sha256'],
         last_validated_compiler_sha256=compiler['sha256'],current_compiler_build_in_progress=False,
         current_baseline_sweep=latest,current_coverage_report=str(coverage_path),
         current_coverage_counts=coverage['counts'],current_coverage_snapshot_compiler_sha256=compiler['sha256'],
         goal_complete=False,snapshot_utc=now)
d['baseline_sweep'].update(live_verified_this_turn=False,
    latest_handle_check='Session 16800 is no longer available to write_stdin; no terminal exit inferred from the missing handle.',
    latest_handle_check_utc=now)
d['verified']['current_compiler_coverage'] = str(coverage_path)
d['verified']['multi_fased_latency_mmio'] = str(work/'verification.json')
d['verified']['fir_diagnostic_archive_recovery'] = str(work/'fir-archive-roundtrip.json')
d['multi_fased_mmio_work'].update(
    status='Selected validation complete: independent per-model banks, aggregate MMIO, MCRFile and catalog binding pass native replay, original source RTL and real target audits. Multiple latency models reach host-memory attachment; DDR timing retains its earlier explicit guard. Full multiple-model simulators and the full matrix remain incomplete.',
    selected_validation_complete=True,source_rtl_validation_complete=True,production_verification_terminal=True,
    source_rtl_comparison_cycles=96000,complete_regression_compiles=12,original_target_profile_probes=10,
    actual_production_models=32,latency_mmio_models=16,latency_exact_helper_body_matches=112,
    latency_wrapper_route_matches=144,latency_statistics_feedback_paths=16,latency_unique_live_helper_paths=112,
    verification=str(work/'verification.json'),latest_named_target_sweep=latest,
    full_multiple_fased_supported=False,full_matrix_complete=False)
d['multi_fased_timing_work']['later_mmio_implementation'] = str(work/'verification.json')
d['remaining_work'][3]='Complete independent DDR timing engines, per-model generated headers and host-memory/address/ID routing. Allocation, UART/TSI, token/counters, ingress, functional responses, all eight LatencyPipe timing stages and nine MMIO/control stages are implemented. Original latency models reach catalog-bound control and the global control master, then reject atomically before multiple host-memory master attachment. Multiple DDR models still reject before combined timing.'
for name in ['storage-archive-verification.json','storage-archive-v2-verification.json','fir-archive-verification.json']:
    a = load(work/name)
    assert a['passed'] and sha(a['journal']) == a['journal_sha256']
    d['storage_deduplication'][name.replace('.json','')] = str(work/name)
    d['storage_deduplication'][name.replace('.json','')+'_restore'] = a['restoration']
d['important_findings'] = [x for x in d['important_findings'] if not x.startswith('Multiple LatencyPipe MMIO:')]
d['important_findings'].append('Multiple LatencyPipe MMIO: nine independent bank/control stages preserve constructor identity, source register behavior, statistics feedback and actual catalog slots. Four source cases pass 96000 production RTL cycles; ten original probes preserve 32 models, with 16 latency models reaching the explicit host-memory master boundary. Full multiple-model simulators remain incomplete.')
status_path.write_text(json.dumps(d,indent=2)+'\n')
upstream_path = root/'automation/config_matrix/upstream.json'
upstream = load(upstream_path)
upstream['native_fased_latency_timing']['later_mmio_implementation'] = str(work/'verification.json')
upstream['native_fased_latency_mmio'] = {
    'compiler_sha256':compiler['sha256'],'verification':str(work/'verification.json'),
    'mmio_control_stages':9,'original_target_profile_probes':10,'original_latency_models_through_catalog_binding':16,
    'production_exact_helper_body_matches':112,'production_wrapper_route_matches':144,
    'production_statistics_feedback_paths':16,'production_unique_live_helper_paths':112,
    'complete_regression_compiles':12,'source_rtl_cases':4,'source_rtl_comparison_cycles':96000,
    'native_production_rtl_emitter':True,'source_build_scope':v['source_build_scope'],
    'comparison_contract':v['source_rtl_comparison_contract'],'control_response_comparison':v['source_rtl_control_response_comparison'],'scope':v['production_scope'],
    'note':'Six bank helpers plus per-model MCRFile preserve constructor geometry, MMIO lanes and accepted-R statistics observation. Split attach and combined add APIs preflight all models. Binding uses the allocated catalog name/slave slot. Source comparison includes all 21 words, independent control stalls, host-only/model-only resets and legal programmable writes; read-only writes are excluded. Headers, independent host-memory masters/address/ID routing and independent DDR timing remain pending.',
    'full_multiple_fased_supported':False,'full_matrix_complete':False}
upstream_path.write_text(json.dumps(upstream,indent=2)+'\n')
print(json.dumps({'compiler':compiler['sha256'],'counts':coverage['counts'],'verification':str(work/'verification.json'),'goal_complete':False},indent=2))
