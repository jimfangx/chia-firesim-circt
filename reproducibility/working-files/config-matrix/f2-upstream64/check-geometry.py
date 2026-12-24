from pathlib import Path
import hashlib, json, subprocess
root = Path.cwd()
work = root / '.local/config-matrix/f2-upstream64'
old = json.loads((root / '.local/config-matrix/nitefury-streams/geometry-verification.json').read_text())
cmd = old['command'][:]
out = work / 'classes'
out.mkdir(exist_ok=True)
cmd[cmd.index('-d') + 1] = str(out)
cmd[-1] = str(work / 'CheckF264.scala')
with (work / 'geometry-scalac.log').open('w') as log:
    result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=180)
record = {'command': cmd, 'returncode': result.returncode,
          'source_sha256': {name: hashlib.sha256(Path(name).read_bytes()).hexdigest()
                            for name in cmd[cmd.index('-d') + 2:]}}
if result.returncode == 0:
    check = old['check_command'][:]
    check[2] = str(out) + ':' + check[2].split(':', 1)[1]
    check[-1] = 'CheckF264'
    result = subprocess.run(check, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
    (work / 'geometry-check.log').write_text(result.stdout)
    record.update(check_command=check, check_returncode=result.returncode)
    if result.returncode == 0:
        record['geometry'] = json.loads(result.stdout.splitlines()[-1])
(work / 'geometry-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({key: value for key, value in record.items() if key not in ['command', 'check_command', 'source_sha256']}))
raise SystemExit(result.returncode)
