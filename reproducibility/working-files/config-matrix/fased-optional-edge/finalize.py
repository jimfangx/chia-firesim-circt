from pathlib import Path
import collections, hashlib, json, shutil
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda name: json.loads((out / name).read_text())
build = load('build-result.json')
assert build['returncode'] == 0 and build['inputs_unchanged'] and build['protected_preserved']
for group in ['source_sha256', 'protected_sha256']:
    assert all(digest(p) == h for p, h in build[group].items())
compiler = load('compiler.json')
assert digest(compiler['path']) == compiler['sha256']
ctest = load('ctest.json')
assert ctest['returncode'] == 0
assert digest(out / 'LastTest.optional-edge.log') == ctest['last_test_sha256']
assert '100% tests passed out of 5' in (out / 'ctest.log').read_text()
reference = load('reference-verification.json')
assert reference['status'] == 'passed' and reference['cases'] == 40
assert digest(out / 'reference.json') == reference['reference_sha256']
assert all(digest(p) == h for p,h in reference['input_sha256'].items())
controls = load('native-controls.json')
regressions = load('regression-results.json')
assert controls['compiler'] == regressions['compiler'] == compiler
assert controls['all_invocations_finished'] and len(controls['cases']) == 24
assert controls['counts'] == {'compiled':23,'expected_source_capacity_rejection':1}
assert len(controls['optional_explicit_equivalence']) == 18
assert all(c['comparison'] == 'identical' for c in controls['optional_explicit_equivalence'])
assert controls['preexisting_explicit_control_rtl_unchanged']
for c in controls['cases']:
    directory = Path(c['command'][c['command'].index('--output-dir')+1])
    for p,h in c.get('products',{}).items(): assert digest(directory / p) == h
    for p,h in c.get('sdk_input_sha256',{}).items(): assert digest(p) == h
    if c['status'] == 'compiled':
        assert c['returncode'] == c['sdk_returncode'] == 0
        assert c['original_optional_constructor_retained'] and c['memory_origins_bound_to_rtl']
    else:
        assert c['platform'] == 'nitefury' and c['returncode'] != 0
assert regressions['all_invocations_finished'] and len(regressions['cases']) == 4
assert all(c['passed'] for c in regressions['cases'])
for c in regressions['cases']:
    directory = Path(c['command'][c['command'].index('--output-dir')+1])
    for p,h in c['products'].items(): assert digest(directory / p) == h
    for p,h in c['input_sha256'].items(): assert digest(p) == h
rtl = load('read-rtl/verification.json')
assert rtl['passed'] and load('read-rtl-terminal.json')['returncode'] == 0
for run in rtl['runs']:
    for p,h in run['sha256'].items(): assert digest(p) == h
production = load('read-production-identity.json')
assert production['status'] == 'passed' and len(production['cases']) == 3
for c in production['cases']:
    assert len(c['modules']) == 4
    for p,h in c['rtl_sha256'].items(): assert digest(p) == h
readref = load('read-reference/reference-generation.json')
assert all(digest(p) == h for p,h in readref['source_sha256'].items())
before = load('before-results.json')
assert [c['returncode'] for c in before['cases']] == [1,0]
previous = json.loads((root / '.local/config-matrix/rocc-blackbox-dependencies/build-result.json').read_text())
changed = [Path(p) for p,h in build['source_sha256'].items() if previous['source_sha256'].get(p) != h]
extra = [root / 'automation/config_matrix/reference/FASEDOptionalEdgeReference.scala']
extra += list((root / 'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs').glob('FASEDOptionalEdgeReference*'))
extra += [Path(p) for p in readref['source_sha256']]
snapshot = out / 'source-snapshot'
snapshot.mkdir(exist_ok=True)
hashes = {}
for p in sorted(set(changed + extra)):
    rel = p.relative_to(root)
    dst = snapshot / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists(): assert digest(dst) == digest(p)
    else: shutil.copyfile(p,dst)
    hashes[str(rel)] = digest(p)
(snapshot / 'manifest.json').write_text(json.dumps({'sha256':hashes,'compiler':compiler},indent=2)+'\n')
evidence = ['build-result.json','compiler.json','ctest.json','LastTest.optional-edge.log',
    'before-results.json','reference-verification.json','reference.json','inputs.json',
    'native-controls.json','regression-results.json','read-rtl/verification.json',
    'read-reference/reference-generation.json','read-rtl-terminal.json',
    'read-production-identity.json','source-snapshot/manifest.json']
record = {'status':'passed','compiler':compiler,
    'scope':'Source-defined FASED CompleteConfig omitted/null edge and region defaults for declared symmetric16/32 native profiles. Raw constructors retained. Synthetic direct-bridge coverage is separate from named target coverage; arbitrary BaseParams/asymmetric numeric configurations remain pending.',
    'original_source_parameter_cases':40,'unit_constructor_variants':160,'unit_negative_cases':520,
    'ctests_passed':5,'native_compile_sdk_passes':23,'expected_capacity_rejections':1,
    'optional_explicit_identical_product_pairs':18,
    'legacy_regression_invocations':4,
    'legacy_product_classifications':dict(collections.Counter(v for c in regressions['cases'] for v in c['classifications'].values())),
    'source_rtl_coverage':dict(sum((collections.Counter(c['coverage']) for c in rtl['runs']),collections.Counter())),
    'production_read_module_identity_cases':3,
    'protected_preserved':True,'source_snapshot':str(snapshot / 'manifest.json'),
    'evidence_sha256':{str(out/p):digest(out/p) for p in evidence},
    'full_matrix_complete':False,'completed_utc':datetime.now(timezone.utc).isoformat()}
(out / 'verification.json').write_text(json.dumps(record,indent=2)+'\n')
status_path = root / '.local/config-matrix/status.json'
status = json.loads(status_path.read_text())
status['fased_optional_edge_work'] = {**record,'verification':str(out/'verification.json'),'verification_sha256':digest(out/'verification.json')}
if status['working_compiler']['sha256'] != compiler['sha256']:
    status['previous_working_compiler_before_optional_edge'] = status['working_compiler']
status['working_compiler'] = {**compiler,'promoted':False,
    'verification':str(out/'verification.json'),'verification_sha256':digest(out/'verification.json'),
    'scope':'FASED optional-edge defaults checkpoint; historical matrix compiler/frontend epochs remain separate.'}
status['next_observed_gap'] = {'gap':'Original LBP32R32WLLC4MB LatencyPipe with LLC profile',
    'reference':str(root/'.local/config-matrix/latency-pipe-llc-gap/verification.json'),
    'native_support_pending':True,'note':'Retain actual LatencyPipe backend and LLC request/response timing. Do not alias to bare LatencyPipe or DDR.'}
status['last_goal_turn_classification'] = {'classification':'progress','utc':record['completed_utc'],
    'evidence':['Omitted-edge defaults corrected and verified against original source:40 parameter cases,160 constructor variants,520 negatives,5 CTests.',
    '23 native compiles+SDK and one expected Nitefury physical-capacity rejection;18 optional/explicit product comparisons identical.',
    'Original/native ReadEgress271706 cycles,100256 host beats; production modules match tested RTL;4 legacy replays49 identical+3 output-path-only.'],
    'full_matrix_complete':False}
status['updated_utc'] = record['completed_utc']
status_path.write_text(json.dumps(status,indent=2)+'\n')
print(json.dumps({k:v for k,v in record.items() if k!='evidence_sha256'},indent=2),flush=True)
