from pathlib import Path
import hashlib, json, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
previous = root / '.local/config-matrix/fased-default-edge-reference'
reference = root / 'automation/config_matrix/reference/FASEDOptionalEdgeReference.scala'
old = json.loads((previous / 'compile.json').read_text())
command = old['command'][:old['command'].index('-d')]
classes = out / 'classes'
classes.mkdir(exist_ok=False)
original = root / 'sims/firesim/sim/midas/src/main/scala/midas/models/dram/FASEDMemoryTimingModel.scala'
command += ['-d', str(classes), str(original), str(reference)]
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
inputs = {**old['input_sha256'], str(reference): digest(reference)}
assert all(digest(p) == h for p, h in inputs.items())
with (out / 'reference-compile.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
assert run.returncode == 0, (out / 'reference-compile.log').read_text()[-4000:]
classpath = command[command.index('-classpath') + 1]
run_command = [command[0], '-Xmx2G', '-cp', str(classes) + ':' + classpath,
               'configmatrix.GenerateFASEDOptionalEdgeReference']
with (out / 'reference.json').open('w') as stdout, (out / 'reference-run.log').open('w') as stderr:
    run = subprocess.run(run_command, cwd=root, stdout=stdout, stderr=stderr)
assert run.returncode == 0
rows = json.loads((out / 'reference.json').read_text())
assert len(rows) == 40 and all(r['max_reads'] == r['max_writes'] and r['read_per_id'] == r['write_per_id'] for r in rows)
assert all(digest(p) == h for p, h in inputs.items())
record = {'status': 'passed', 'compile_command': command, 'run_command': run_command,
          'input_sha256': inputs, 'cases': 40, 'reference_sha256': digest(out / 'reference.json'),
          'scope': 'Actual original BaseConfig defaults with absent edge, absent ID-reuse/maxFlight, and bounded alternatives; declared16/32 symmetric profiles. Parameter-only evidence; does not establish hardware validity for tiny address widths.'}
(out / 'reference-verification.json').write_text(json.dumps(record, indent=2) + '\n')
target = root / 'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/FASEDOptionalEdgeReference.json'
target.write_bytes((out / 'reference.json').read_bytes())
target.with_name('FASEDOptionalEdgeReference.provenance.json').write_text(json.dumps(record, indent=2) + '\n')
print('Original optional-edge reference passed40 parameter cases', flush=True)
