from pathlib import Path
import hashlib, json, subprocess, time
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
source = root / 'sims/firesim/sim/goldengate-circt'
build = root / '.local/goldengate-circt-tests'
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
files = [p for p in source.rglob('*') if p.is_file() and
         (p.suffix in ['.cpp', '.h'] or p.name == 'CMakeLists.txt')]
inputs = {str(p): digest(p) for p in files}
protected = {str(p): digest(p) for p in [root / '.classpath_cache/firechip.jar',
             build / 'goldengate-print-binding-test']}
assert protected[str(root / '.classpath_cache/firechip.jar')] == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
command=[str(root/'.conda-env/bin/cmake'),'--build',str(build),'--parallel','2','--target',
 'goldengate-circt','goldengate-control-write-dispatch-test','goldengate-control-read-dispatch-test',
 'goldengate-control-widget-writes-test','goldengate-simulation-master-test',
 'goldengate-nic-loopback-control-test','goldengate-f1-shim-test','goldengate-control-master-test','goldengate-simulation-master-control-test','goldengate-fpga-top-shell-test','goldengate-assertion-bridge-test','goldengate-autocounter-bridge-test','goldengate-fpga-managed-control-routing-test']
record = {'command': command, 'source_sha256': inputs, 'protected_sha256': protected,
          'started_utc': datetime.now(timezone.utc).isoformat()}
(out / 'build-start.json').write_text(json.dumps(record, indent=2) + '\n')
start = time.monotonic()
with (out / 'build.log').open('w') as log:
    run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
record.update(returncode=run.returncode, seconds=round(time.monotonic() - start, 3),
              completed_utc=datetime.now(timezone.utc).isoformat(),
              inputs_unchanged=all(digest(p) == h for p, h in inputs.items()),
              protected_preserved=all(digest(p) == h for p, h in protected.items()))
(out / 'build-result.json').write_text(json.dumps(record, indent=2) + '\n')
print('Control address width native build terminal', run.returncode, flush=True)
assert record['inputs_unchanged'] and record['protected_preserved']
raise SystemExit(run.returncode)
