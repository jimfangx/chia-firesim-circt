from pathlib import Path
import copy
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


rowpath = base / 'radiance-current-other9-platform-baselines-20261122/rows/a1fc84cf5a24093a2ef67225b14948af5a0dc6fb3a9f8835953a21f6b49b5674/result.json'
row = load(rowpath)
assert row['status'] == 'compile_failed' and row['platform'] == 'nitefury' and row['returncode'] == 1 and not row['timeout']
assert row['stderr_tail'].strip() == 'goldengate-circt: LoadMem requests: LoadMem allocation exceeds physical host memory capacity'
inputs = Path(row['input_dir'])
assert all(digest(inputs / n) == h for n, h in row['inputs'].items())
annotations = load(inputs / 'FireSim.anno.json')
constructors = [a['widgetConstructorKey'] for a in annotations if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
assert len(constructors) == 2 and {c['memoryRegionName'] for c in constructors} == {'MainMemory_0'}
actual = [dict(name=c['memoryRegionName'], bits=c['axi4Widths']['addrBits'],
               sets=[[a['base'], a['mask']] for a in c['axi4Edge']['address']]) for c in constructors]
cases = [dict(name='actual_Radiance_Nitefury_1GiB', host_bits=30, constructors=actual),
         dict(name='same_actual_Radiance_2GiB_boundary', host_bits=31, constructors=actual),
         dict(name='same_actual_Radiance_F2_64GiB', host_bits=36, constructors=actual),
         dict(name='synthetic_1GiB_exact_capacity_control', host_bits=30,
              constructors=[dict(name='boundary_control', bits=32, sets=[[0x80000000, 0x3fffffff]])])]
casepath = out / 'cases.json'
casepath.write_text(json.dumps(dict(cases=cases), indent=2) + '\n')
metadata = load(base / 'memory-regions/reference-scalac.json')
assert metadata['returncode'] == 0
pins = {str(p): digest(p) for p in [Path(__file__), rowpath, casepath, base / 'memory-regions/reference-scalac.json',
    root / 'sims/firesim/sim/midas/src/main/scala/midas/Config.scala',
    root / 'sims/firesim/sim/midas/src/main/scala/configs/CompilerConfigs.scala',
    root / 'sims/firesim/sim/midas/src/main/scala/midas/widgets/UsesHostDRAM.scala',
    root / 'sims/firesim/sim/goldengate-circt/include/goldengate/HostMemoryAllocation.h']}
for name, h in metadata['source_sha256'].items():
    assert digest(root / name) == h
    pins[str(root / name)] = h
query = out / 'PlatformMemoryParameters.scala'
query.write_text('''object PlatformMemoryParameters extends App {
  import midas.core._
  for ((name, p) <- Seq("nitefury" -> new firesim.configs.BaseNitefuryConfig,
                       "f2" -> new firesim.configs.BaseF2Config)) {
    val bytes = p(HostMemChannelKey).size
    val channels = p(HostMemNumChannels)
    println(s"PLATFORM_MEMORY $name $bytes $channels ${bytes * channels}")
  }
}
''')
pins[str(query)] = digest(query)
extra = root / 'sims/firesim/sim/midas/src/main/scala/configs/FASEDTargetConfigs.scala'
pins[str(extra)] = digest(extra)
classes = out / 'classes'
classes.mkdir(exist_ok=False)
command = metadata['command'][:]
command[command.index('-d') + 1] = str(classes)
# Shadow stale dependency classes by compiling both complete current platform files.
command.extend([str(root / 'sims/firesim/sim/midas/src/main/scala/midas/Config.scala'), str(root / 'sims/firesim/sim/midas/src/main/scala/configs/CompilerConfigs.scala'), str(root / 'sims/firesim/sim/midas/src/main/scala/configs/FASEDTargetConfigs.scala'), str(query)])
cp = command[command.index('-classpath') + 1]
for p in cp.split(':'):
    pins[p] = digest(p)
record = dict(status='running_actual_source_allocator_and_platform_parameter_reference', input_sha256=pins,
    compile_command=command,
    scope='Read-only classification of one actual original RadianceCluster/Nitefury baseline. Recompile complete current Config.scala,CompilerConfigs.scala,FPGATop.scala and its source reference, avoiding stale dependency classes, using exact actual two striped FASED constructor address sets. Query original compiled Nitefury/F2 Config parameters. Compare actual native capacity rejection against original allocator, with unchanged target at2GiB and64GiB and a synthetic1GiB boundary control. Not a successful compilation, global target exclusion or wholematrix/runtime/FPGA pass.',
    full_matrix_complete=False)
proofpath = out / 'verification.json'
assert not proofpath.exists()


def save():
    assert all(digest(p) == h for p, h in pins.items())
    proofpath.write_text(json.dumps(record, indent=2) + '\n')


save()
with (out / 'scalac.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0
classpath = str(classes) + ':' + cp
querycommand = [command[0], '-Xmx1G', '-cp', classpath, 'PlatformMemoryParameters']
run = subprocess.run(querycommand, cwd=root, capture_output=True, text=True)
(out / 'platform-parameters.log').write_text(run.stdout + run.stderr)
assert run.returncode == 0
parameters = {}
for line in run.stdout.splitlines():
    if line.startswith('PLATFORM_MEMORY '):
        _, name, size, channels, total = line.split()
        parameters[name] = dict(bytes_per_channel=int(size), channels=int(channels), total_bytes=int(total))
assert parameters['nitefury'] == dict(bytes_per_channel=1 << 30, channels=1, total_bytes=1 << 30)
assert parameters['f2']['total_bytes'] == 1 << 36
oraclepath = out / 'oracle.json'
runcommand = [command[0], '-Xmx2G', '-cp', classpath, 'GenerateHostMemoryAllocationReference', str(casepath), str(oraclepath)]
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
pins[str(test)] = digest(test)
pins[str(oraclepath)] = digest(oraclepath)
record.update(status='passed_current_source_Radiance_Nitefury_capacity_rejection_and_boundary_controls',
    decision='source_platform_unsupported', original_native_status=row['status'],
    unchanged_target_requested_bytes=1 << 31, original_platform_capacity_bytes=1 << 30,
    original_platform_parameters=parameters, actual_striped_constructors=actual,
    original_source_oracle=oracle, parameter_command=querycommand,
    original_allocator_command=runcommand, native_allocator_test_command=testcommand,
    native_allocator_test_returncode=0, source_and_native_rejections_agree=True)
save()
print(record['status'], flush=True)
