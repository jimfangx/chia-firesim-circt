from pathlib import Path
from datetime import datetime, timezone
import hashlib, json, shlex, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
checks_out = out / 'integration-check-v2'
checks_out.mkdir(exist_ok=False)
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text())
runtime = load(out / 'verification.json')
assert runtime['status'] == 'passed' and runtime['all_invocations_finished']
assert all(digest(p) == h for p, h in runtime['input_sha256'].items())
assert (out / 'bridges/peek_poke.cc').read_bytes() == (root / 'sims/firesim/sim/midas/src/main/cc/bridges/peek_poke.cc').read_bytes()
record = {'status': 'running', 'input_sha256': {str(out / 'verification.json'): digest(out / 'verification.json'),
          str(Path(__file__)): digest(Path(__file__))}, 'checks': [], 'all_invocations_finished': False,
          'scope': 'Syntax-check actual firesim_top integration overlay, generated per-original-target SPI metadata and source-backend factory against actual SDK headers. Runtime factory/coordinator protocol is independently executed on native FAME+AXI fixtures. Full original-controller execution, normal build-system installation and option crossbar remain pending.',
          'full_matrix_complete': False}
def save():
    assert all(digest(p) == h for p, h in record['input_sha256'].items())
    (checks_out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
save()
many = out / 'config-many-v2'
cmd = ['python3', str(out / 'generate-config.py'), '--input', str(root / '.local/config-matrix/spi-flash-frontend-20261122/elaborations/ManyPeripheralsRocketConfig-firesim'), '--output', str(many)]
subprocess.run(cmd, cwd=root, check=True)
for name, directory, model, enabled in [('large-rom', out / 'config-ro256m', 'ro256m', True),
                                        ('small-rw', out / 'config-rw1m', 'rw1m', True),
                                        ('many-peripherals', many, 'ro256m', True),
                                        ('ordinary-driver', out / 'config-ro256m', 'ro256m', False)]:
    metadata = load(directory / 'verification.json')
    dep = checks_out / (name + '-driver.d')
    cmd = ['/usr/bin/c++', '-std=c++17', '-fsyntax-only', '-MMD', '-MF', str(dep), '-MT', 'firesim-runtime',
           '-I' + str(directory), '-I' + str(out),
           '-I' + str(root / '.local/config-matrix/spi-flash-host-source-20261122' / ('obj-' + model)),
           '-I' + str(root / 'sims/firesim/sim/midas/src/main/cc'),
           '-I' + str(root / 'generators/firechip/bridgestubs/src/main/cc'),
           '-I' + str(root / '.conda-env/include'),
           '-I' + str(root / '.conda-env/share/verilator/include'),
           '-I' + str(root / '.conda-env/share/verilator/include/vltstd')]
    if enabled:
        cmd += ['-DFIRESIM_SOURCE_SPI_FLASH'] + ['-D' + d for d in metadata['backend_compile_defines']]
    cmd += [str(out / 'firesim_top.cc')]
    with (checks_out / (name + '-driver.log')).open('w') as log:
        result = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    check = {'name': name, 'command': cmd, 'returncode': result.returncode}
    if not result.returncode:
        files = shlex.split(dep.read_text().replace('\\\n', ' ').split(':', 1)[1])
        check['input_sha256'] = {str(Path(p).resolve()): digest(p) for p in files}
        record['input_sha256'].update(check['input_sha256'])
    record['checks'].append(check)
    save()
    print('FireSim source-backed SPI driver integration', name, result.returncode, flush=True)
    assert result.returncode == 0
record.update(status='passed', all_invocations_finished=True,
              finished_utc=datetime.now(timezone.utc).isoformat())
save()
