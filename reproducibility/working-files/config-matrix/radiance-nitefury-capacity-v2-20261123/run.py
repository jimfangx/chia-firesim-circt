from pathlib import Path
import copy
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
prior = base / 'radiance-nitefury-capacity-20261123'
load = lambda p: json.loads(Path(p).read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
first = load(prior / 'verification.json')
assert all(digest(p) == h for p, h in first['input_sha256'].items())
pins = {str(p): digest(p) for p in [Path(__file__), prior / 'verification.json', prior / 'run.log', prior / 'scalac.log']}
pins.update(first['input_sha256'])
classes = prior / 'classes'
pins.update({str(p): digest(p) for p in classes.rglob('*.class')})
compilecommand = first['compile_command']
cp = str(classes) + ':' + compilecommand[compilecommand.index('-classpath') + 1]
command = [compilecommand[0], '-Xmx1G', '-cp', cp, 'PlatformMemoryParameters']
run = subprocess.run(command, cwd=root, capture_output=True, text=True)
(out / 'platform-parameters.log').write_text(run.stdout + run.stderr)
assert run.returncode == 0
parameters = {}
for line in run.stdout.splitlines():
    if line.startswith('PLATFORM_MEMORY '):
        _, name, size, channels, total = line.split()
        parameters[name] = dict(bytes_per_channel=int(size), channels=int(channels), total_bytes=int(total))
assert parameters == dict(nitefury=dict(bytes_per_channel=1 << 30, channels=1, total_bytes=1 << 30),
                          f2=dict(bytes_per_channel=1 << 34, channels=1, total_bytes=1 << 34))
cases = copy.deepcopy(load(prior / 'cases.json'))
cases['cases'][2].update(name='same_actual_Radiance_original_F2_16GiB', host_bits=34)
casepath = out / 'cases.json'
casepath.write_text(json.dumps(cases, indent=2) + '\n')
oraclepath = out / 'oracle.json'
runcommand = [compilecommand[0], '-Xmx2G', '-cp', cp, 'GenerateHostMemoryAllocationReference', str(casepath), str(oraclepath)]
with (out / 'reference.log').open('w') as log:
    run = subprocess.run(runcommand, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
oracle = load(oraclepath)
assert len(oracle) == 4 and [c['passed'] for c in oracle] == [False, True, True, True]
assert 'Total requested DRAM of 2147483648B, exceeds host capacity of 1073741824B' in oracle[0]['error']
assert oracle[1]['total_bytes'] == oracle[2]['total_bytes'] == 1 << 31
assert len(oracle[1]['regions']) == 1 and oracle[1]['regions'][0]['requested_bytes'] == 1 << 31
test = root / '.local/goldengate-circt-tests/goldengate-host-memory-allocation-test'
testcommand = [str(test), str(oraclepath)]
run = subprocess.run(testcommand, cwd=root, capture_output=True, text=True)
(out / 'native-allocation-test.log').write_text(run.stdout + run.stderr)
assert run.returncode == 0, run.stderr
for p in [casepath, oraclepath, test, out / 'platform-parameters.log', out / 'native-allocation-test.log']:
    pins[str(p)] = digest(p)
assert all(digest(p) == h for p, h in pins.items())
record = dict(status='passed_original_source_Radiance_Nitefury_capacity_rejection_and_boundary_controls',
    input_sha256=pins, decision='source_platform_unsupported', original_native_status='compile_failed',
    unchanged_target_requested_bytes=1 << 31, original_platform_capacity_bytes=1 << 30,
    original_platform_parameters=parameters, original_source_oracle=oracle,
    parameter_command=command, original_allocator_command=runcommand,
    native_allocator_test_command=testcommand, native_allocator_test_returncode=0,
    source_and_native_rejections_agree=True,
    prior_attempt='Retained first attempt compiled original sources and queried actual parameters, then stopped at an incorrect Python expectation of64GiB for F2. Original Scala reports16GiB. This attempt reuses those exact compiled classes, pins every class byte, reruns the query and uses the actual16GiB F2 capacity. No source, target or native failure receipt changed.',
    scope='One actual original RadianceCluster/Nitefury baseline. Exact original two striped FASED constructor address sets passed into freshly source-compiled complete FPGATop allocator. The original1GiB Nitefury profile rejects the original2GiB allocation; identical unchanged target fits exact2GiB and original16GiB F2 controls. Synthetic1GiB boundary also passes. Native allocator binary agrees. A source platform rejection is not a successful compilation or a global target exclusion. No other cells, runtime/FPGA or wholematrix proof.',
    full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], flush=True)
