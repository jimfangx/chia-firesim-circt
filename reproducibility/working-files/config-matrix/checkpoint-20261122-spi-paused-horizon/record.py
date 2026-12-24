from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
import hashlib,json
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;base=root/'.local/config-matrix'
def D(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for data in iter(lambda:stream.read(1024*1024),b''):h.update(data)
 return h.hexdigest()
load=lambda p:json.loads(Path(p).read_text())
proofs={}
for label,name in {
 'SPI_horizon_original_bug':'spi-horizon-20261122/before-result.json',
 'SPI_horizon_source_oracle':'spi-horizon-20261122/oracle.json',
 'SPI_horizon_fix_and_unsettled_fault':'spi-horizon-20261122/after-result.json',
 'SPI_actual_run_loop_and_cache_resume':'spi-horizon-20261122/followups-v2.json',
 'SPI_actual_zero_cycle_and_source_guards':'spi-horizon-20261122/zero-result.json',
 'SPI_current_all9_controller_protocol_recovery':'spi-horizon-controller-recovery-20261122/verification.json',
 'SPI_current_actual_F2_driver':'spi-public-runtime-horizon-20261122/verification.json',
 'SPI_current_actual_F2_driver_independent':'spi-public-runtime-horizon-20261122/independent-verification.json',
 'SPI_previous_runtime_epoch_archive':'spi-horizon-20261122/source-before/manifest.json',
 'SPI_previous_source_context_epoch_archive':'spi-context-preservation-20261122/source-before/manifest.json',
 'SPI_first_lifecycle_fixture_epoch_archive':'spi-horizon-20261122/followups-v1-source/manifest.json',
 'DebugROB_literal_original_component':'debug-rob-source-20261122/verification.json',
 'DebugROB_public_current_source_component':'debug-rob-public-source-v2-20261122/verification.json',
 'DebugROB_public_current_independent':'debug-rob-public-source-v2-20261122/independent-verification.json',
 'DebugROB_first_public_epoch_archive':'debug-rob-public-source-20261122/source-before-v2/manifest.json',
 'HLS_all168_native':'gcd-hls-busy-recovery-20261122/summary-all168.json',
 'HLS_all168_SDK':'gcd-hls-busy-recovery-20261122/sdk-all168.json',
 'HLS_all168_independent':'gcd-hls-busy-recovery-20261122/independent-all168-verification.json',
}.items():
 p=base/name;assert p.is_file(),str(p);proofs[label]={'path':str(p),'sha256':D(p)}
for label in ['SPI_actual_run_loop_and_cache_resume','SPI_actual_zero_cycle_and_source_guards','SPI_current_all9_controller_protocol_recovery','SPI_current_actual_F2_driver','SPI_current_actual_F2_driver_independent','DebugROB_public_current_source_component','DebugROB_public_current_independent']:
 d=load(proofs[label]['path']);assert d['status']=='passed'
 for f,h in d.get('input_sha256',{}).items():assert D(f)==h,f
native=load(proofs['HLS_all168_native']['path']);sdk=load(proofs['HLS_all168_SDK']['path'])
assert native['counts']=={'compiled':168} and native['selection_complete'];assert sdk['status']=='passed' and sdk['verified_rows']==168 and sdk['selection_complete']
hls_full=base/'gcd-hls-busy-recovery-20261122/verification-all168.json'
if hls_full.exists():
 hls=load(hls_full);assert hls['status']=='passed' and hls['verified_cells']==168;proofs['HLS_all168_full_source_resource_activation']={'path':str(hls_full),'sha256':D(hls_full)}
counts={}
for name in ['spi-cs-observer-20261122','gcd-hls-busy-recovery-20261122','constellation-target-baseline-20261122','unit-observer-matrix-20261122','current-frontend-crossbar-baseline-20261120']:
 rows=list((base/name/'rows').glob('*/result.json'));counts[name]={'rows':len(rows),'counts':dict(Counter(load(p)['status'] for p in rows))}
compiler=load(base/'hls-external-dependencies-v2-20261122/compiler.json');assert D(compiler['path'])==compiler['sha256']
protected={'.classpath_cache/firechip.jar':'77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499','.local/goldengate-circt-tests/goldengate-print-binding-test':'840e509b63b8aac910e02505279219a9c10c6319ba791adb5da1a62c729a8c45'}
for f,h in protected.items():assert D(root/f)==h,f
paths=[Path(__file__),root/'automation/config_matrix/ELIGIBILITY.md',root/'automation/config_matrix/debug_rob_source.py',*sorted((root/'automation/config_matrix/reference/debug_rob').glob('*')),*sorted((root/'automation/config_matrix/reference/spi_flash').glob('*'))]
record={
 'status':'progress_checkpoint','recorded_utc':datetime.now(timezone.utc).isoformat(),
 'previous_goal_turn_classification':'verified wait: status turn polled four live sweeps and inspected first paused-horizon fix evidence; no source changes',
 'current_goal_turn_classification':'progress: stopped-horizon write bug reproduced/fixed; actual run-loop final/profile/termination/zero-cycle and cache/resume/fault tests completed; all9original controllers recovered; actual F2 driver rebuilt and independently audited; reusable literal original DebugROB source checker and three faults completed; HLS all168 native and SDK complete, final source audit separately pending unless listed',
 'full_goal_status':'active and incomplete: full eligible Chipyard/library targets x genuine FireSim options x every supported platform unchanged',
 'proofs':proofs,'current_counts':counts,'compiler':compiler,'compiler_sources_changed_this_turn':False,
 'protected_artifacts':protected,'source_sha256':{str(p):D(p) for p in paths if p.is_file()},
 'SPI_paused_horizon':{'source_write_frame':2315,'address':1048572,'before':231,'after':169,'settle_additional_target_edges':0,'settle_additional_cycle_credits':0,'settle_MMIO_writes':0,'cached_response_consumed_once_on_resume':True,'old_actual_run_loop_final_and_profile_tests_still_fail':True,'actual_run_loop_max_final_profile_stop_abort_and_zero_tests_pass':True,'termination_exit_code':37,'aborted_inflight_scope':'No response or STEP published after termination; one nonblocking DONE read. Already credited target edge may finish during MMIO; that abort is not guaranteed to settle source pins. No wait is introduced solely to flush. Clean completed-edge termination commits the final source write.','all9original_controller_cases_pass_current_headers':True,'actual_F2_ELF_linked_and_readelf_checked':True,'F2_binary_executed':False,'FPGA_opened':False},
 'DebugROB_source_component':{'public_checker':'automation/config_matrix/debug_rob_source.py','source_RTL_and_CPP_unmodified':True,'coverage':load(base/'debug-rob-public-source-v2-20261122/verification.json')['coverage'],'fault_controls':['missing pop falling edge','truncated 512-bit writeback','hart ID bit31 alias'],'FireSim_adapter_complete':False,'new_original_target_native_passes':0},
 'HLS168':{'native_compiled':168,'SDK_verified':168,'full_source_resource_activation_audit_complete':hls_full.exists()},
 'live_handles_last_confirmed':{'HLS168_final_audit':27229,'Constellation101_all10':35967,'SPI540':88840,'unit_observer360':89890,'indexed_cloned64V4':30284,'original_cloned64V4':2614,'cloned_Vitis13':64954,'historical_baseline':44858,'old_SPI_context_cleanup_1':22143,'old_SPI_context_cleanup_2':66689,'old_unbounded_SPI_early_STEP_negative':11134},
 'terminal_this_turn':{'horizon_initial_fix':39631,'SPI_resume_runloop_v1':97181,'SPI_resume_runloop_v2':39401,'SPI_all9_controller_recovery':3262,'SPI_current_actual_F2_build':9490,'SPI_actual_zero_cycle':34744,'SPI_current_F2_independent':53196,'DebugROB_original_component':29645,'DebugROB_public_component_v1':15782,'DebugROB_public_component_v2':52085},
 'remaining':['SPI540 and Constellation all-platform sweeps and complete audits','unit observer sweep and huge cloned core cases','faithful DebugROB bridge for five original targets; literal component is not that bridge','faithful original NoC traffic-evaluation adapter for nine targets','remaining eligible targets, generator/parameter/profile/instrumentation/partition/platform matrix'],
 'full_matrix_complete':False,
}
if load(base/'gcd-hls-busy-recovery-20261122/launch.json')['all_invocations_finished']:
 record['live_handles_last_confirmed'].pop('HLS168_final_audit',None)
 record['terminal_this_turn']['HLS168_full_source_resource_activation_audit']=27229
 record['HLS168']['terminal_confirmed']=True
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({'checkpoint':str(out/'verification.json'),'counts':counts,'HLS_full_audit_complete':hls_full.exists()}))
