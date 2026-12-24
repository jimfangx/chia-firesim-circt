from pathlib import Path
import datetime
import hashlib
import json
import subprocess
import sys

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-ddr-mmio'
label = sys.argv[1]
assert label in ['named', 'other-platform']
proof = json.loads((work / 'verification.json').read_text())
compiler = json.loads((work / 'compiler.json').read_text())
assert proof['passed'] and hashlib.sha256(Path(compiler['path']).read_bytes()).hexdigest() == compiler['sha256'] == proof['compiler_sha256']
command = json.loads((work / (label + '-survey-command.json')).read_text())
seed = json.loads((work / (label + '-source-cache-reuse.json')).read_text())
record = dict(launched_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    compiler_sha256=compiler['sha256'], source_cache_receipts=len(seed['source_receipts']), command=command)
launch = work / (label + '-survey-launch.json')
assert not launch.exists(), 'refusing to relaunch an existing survey'
launch.write_text(json.dumps(record, indent=2) + '\n')
print('Launching', label, 'all eligible targets', flush=True)
with (work / (label + '-survey.log')).open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
(work / (label + '-survey-terminal.json')).write_text(json.dumps(dict(
    returncode=result.returncode, completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()), indent=2) + '\n')
raise SystemExit(result.returncode)
