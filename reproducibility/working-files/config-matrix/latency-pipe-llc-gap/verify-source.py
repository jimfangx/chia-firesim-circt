from pathlib import Path
import hashlib, json, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
previous = json.loads((root / '.local/config-matrix/fased-default-edge-reference/compile.json').read_text())
command = previous['command'][:previous['command'].index('-d')]
classes = out / 'classes'
classes.mkdir(exist_ok=False)
sources = [root / 'sims/firesim/sim/midas/src/main/scala/midas/models/dram/FASEDMemoryTimingModel.scala',
           root / 'sims/firesim/sim/midas/src/main/scala/configs/FASEDTargetConfigs.scala',
           root / 'automation/config_matrix/reference/LatencyPipeLLCParameters.scala']
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
inputs = {str(p): digest(p) for p in sources}
command += ['-d', str(classes)] + list(map(str, sources))
with (out / 'compile.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0, (out / 'compile.log').read_text()[-4000:]
run_command = [command[0], '-Xmx2G', '-cp', str(classes) + ':' + command[command.index('-classpath') + 1],
               'configmatrix.GenerateLatencyPipeLLCParameters']
with (out / 'source-parameters.json').open('w') as stdout, (out / 'run.log').open('w') as stderr:
    run = subprocess.run(run_command, cwd=root, stdout=stdout, stderr=stderr)
assert run.returncode == 0, (out / 'run.log').read_text()[-4000:]
result = json.loads((out / 'source-parameters.json').read_text())
assert result['timing_model'] == 'midas.models.LatencyPipeConfig' and result['use_llc']
assert all(digest(p) == h for p, h in inputs.items())
failures = []
directory = root / '.local/config-matrix/library-rocc-memory-counter-crossbar-v2-20261120'
for p in directory.glob('rows/*/result.json'):
    row = json.loads(p.read_text())
    if row['settings']['memory'] == 'LBP32R32WLLC4MB':
        assert row['status'] == 'compile_failed' and 'unsupported Golden Gate platform configuration' in row['stderr_tail']
        failures.append({'receipt': str(p), 'receipt_sha256': digest(p), 'profile': row['profile'],
                         'compiler_sha256': row['compiler_sha256'], 'diagnostic': row['stderr_tail']})
assert len(failures) >= 6
record = {'status': 'native_feature_pending', 'source_reference_passed': True,
          'compile_command': command, 'run_command': run_command, 'source_sha256': inputs,
          'original_parameters': result, 'observed_rejections': failures,
          'scope': 'Valid source memory profile, not target ineligibility. Requires LLC request/response integration around LatencyPipe, matching MMIO/driver layout and runtime timing. Mapping this name to DDR3 or bare LatencyPipe would change source behavior.',
          'native_change_made': False, 'full_matrix_complete': False}
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print('Source confirms latency-pipe+LLC profile; six native recipe rejections recorded', flush=True)
