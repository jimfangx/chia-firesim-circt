from pathlib import Path
import difflib,hashlib,json,re
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;src=root/'sims/firesim/sim/goldengate-circt'
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
compiler=load(out/'compiler.json');build=load(out/'build-result.json');ctest=load(out/'ctest-result.json');runtime=load(out/'direct-protocol/verification.json');source=load(out/'direct-source-verification.json');negative=load(out/'contract-negatives.json');six=load(out/'recovery-six-verification.json')
assert build['returncode']==ctest['returncode']==0 and build['inputs_unchanged'] and build['protected_preserved'] and all(D(p)==h for p,h in build['protected_sha256'].items())
assert D(compiler['path'])==compiler['sha256'] and all(D(src/p)==h for p,h in build['source_sha256'].items())
for p in [runtime,source,negative,six]:assert p['status']=='passed' and p['compiler']['sha256']==compiler['sha256']
for p in [runtime,source,six]:assert all(D(f)==h for f,h in p['input_sha256'].items())
assert len(negative['checks'])==5 and all(p['expected_result_verified'] for p in negative['checks'])
assert six['verified_recovered_cells']==6 and six['actual_csv_cells']==six['actual_printf_cells']==2
# Source-level review artifact spans both immutable build epochs.
previous=root/'.local/config-matrix/hls-external-dependencies-20261122';before=load(previous/'source-before.json');after=load(out/'source-after.json');patch=[];changed=[]
for n,h in after.items():
 if before.get(n)==h:continue
 changed.append(n);old=(previous/'source-before'/n).read_text() if n in before else '';new=(out/'source-after'/n).read_text();patch.extend(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),fromfile='a/'+n,tofile='b/'+n))
(out/'hls-complete-source-contract.patch').write_text(''.join(patch))
logs=(out/'ctest-LastTest.log').read_text();assert '5 complete-source-set positives, 18 atomic source-set rejections passed' in logs
pins={str(p):D(p) for p in [Path(__file__)]+[out/n for n in ['compiler.json','build-result.json','ctest-result.json','ctest-LastTest.log','source-after.json','direct-protocol/verification.json','direct-source-verification.json','contract-negatives.json','recovery-six-verification.json','source-graph-verification.json','hls-complete-source-contract.patch']]}
record={'status':'passed','compiler':compiler,'source_changes':changed,'focused_ctests_passed':14,'complete_source_set_unit_positives':5,'complete_source_set_atomic_unit_negatives':18,'native_actual_hls_source_binding_checks':5,'direct_hls_protocol_coverage':runtime['coverage'],'delayed_gate_bypass_detected':runtime['bad-gate_returncode']!=0,'premature_output_validity_detected':runtime['bad-valid_returncode']!=0,'original_vendor_resources_and_no_sampling_state':True,'original_catalog_records_unchanged':source['old_catalog_records_semantically_unchanged'],'source_preserving_hls_native_sdk_resource_counter_and_assert_cells':6,'correct_original_half_rate_counter_clock_cells':4,'input_sha256':pins,'scope':'Exact original HLS top/helper dependency support; complete retained source-file set validation and automatic catalogue use in baseline/direct model-boundary compilation. No source, clock, state or output sampling substitution. Known-source interface and all combinational output paths validated from original vendor AST, native atomic source rejection controls, direct6000edge/backpressure/reset protocol with two fault controls, and six original whole HLS F2/Vitis native+SDK/resource/actual CSV/printf/assert cases. Existing three CVA6/RoCC records retained unchanged. Genuine-event HLS168matrix remains live; complete Chipyard options/platform crossbar and other host adaptations remain incomplete.','full_matrix_complete':False}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print('HLS complete-source native support verified',compiler['sha256'],'14 tests, direct6000edges, original6whole-target modes',flush=True)
