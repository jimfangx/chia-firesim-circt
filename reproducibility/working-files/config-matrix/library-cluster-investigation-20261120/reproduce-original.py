from pathlib import Path
import fcntl, hashlib, json, os, subprocess, time
from datetime import datetime, timezone

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
inventory = json.loads((root / '.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json').read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert digest(inventory['frontend']) == inventory['frontend_sha256']
sources = {str(root / p): h for p, h in inventory['library_source_inputs'].items()}
assert all(digest(p) == h for p, h in sources.items())
directory = out / 'original-harness'
directory.mkdir(exist_ok=False)
command = [inventory['java'], '-Xmx8G', '-cp', inventory['frontend'],
           'chipyard.Generator', '--target-dir', str(directory), '--name', 'Original',
           '--top-module', 'freechips.rocketchip.system.TestHarness',
           '--configs', 'freechips.rocketchip.system.ClusterConfig']
record = {'command': command, 'working_directory': str(root / 'generators/rocket-chip'),
          'frontend_sha256': inventory['frontend_sha256'], 'source_sha256': sources,
          'scope': 'Unadapted original TestHarness and ClusterConfig; no FireSim config fragments or bridges.',
          'queued_utc': datetime.now(timezone.utc).isoformat()}
(out / 'original-start.json').write_text(json.dumps(record, indent=2) + '\n')
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
with (root / '.local/config-matrix/frontend.lock').open('w') as lock:
    fcntl.flock(lock, fcntl.LOCK_EX)
    record['started_utc'] = datetime.now(timezone.utc).isoformat()
    start = time.monotonic()
    print('Original ClusterConfig TestHarness started under frontend lock', flush=True)
    with (directory / 'stdout.log').open('w') as stdout, (directory / 'stderr.log').open('w') as stderr:
        run = subprocess.run(command, cwd=record['working_directory'], env=env, stdout=stdout, stderr=stderr)
record.update(returncode=run.returncode, seconds=round(time.monotonic() - start, 3),
              completed_utc=datetime.now(timezone.utc).isoformat(),
              frontend_unchanged=digest(inventory['frontend']) == inventory['frontend_sha256'],
              sources_unchanged=all(digest(p) == h for p, h in sources.items()))
record['stderr_tail'] = (directory / 'stderr.log').read_text()[-10000:]
(out / 'original-result.json').write_text(json.dumps(record, indent=2) + '\n')
assert record['frontend_unchanged'] and record['sources_unchanged']
print('Original ClusterConfig reference terminal', run.returncode, record['stderr_tail'][-2500:], flush=True)
