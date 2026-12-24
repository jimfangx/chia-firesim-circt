from pathlib import Path
import hashlib
import json
import subprocess
import time

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
architectureproof = root / '.local/config-matrix/memory-activation-audit-20261123/verification.json'
while True:
    try:
        native = load(out / 'memory360-launch.json')
    except (FileNotFoundError, json.JSONDecodeError):
        time.sleep(5)
        continue
    if native['status'] == 'native_terminal_pending_actual360_row_and_product_audits':
        assert native['all360_actual_rows_compiled'], native['row_counts']
        break
    time.sleep(5)
proof = load(architectureproof)
assert proof['status'] == 'passed_540_actual_SPI_memory_architecture_cells_and_negative_controls'
assert all(digest(p) == sha for p, sha in proof['input_sha256'].items())
for script, logname in [('audit-memory360-full-RTL.py', 'memory360-full-RTL.log'),
                        ('audit-memory360-activation.py', 'memory360-activation.log'),
                        ('verify-all360.py', 'memory360-independent.log')]:
    with (out / logname).open('w') as log:
        run = subprocess.run(['python3', str(out / script)], cwd=root, stdout=log, stderr=subprocess.STDOUT)
    if run.returncode:
        raise SystemExit(run.returncode)
