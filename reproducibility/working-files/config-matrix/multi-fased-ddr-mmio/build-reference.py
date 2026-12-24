from pathlib import Path
import datetime
import hashlib
import json
import subprocess

root = Path.cwd()
work = root / '.local/config-matrix/multi-fased-ddr-mmio'
old = json.loads((root / '.local/config-matrix/ddr-organizations/reference-scalac.json').read_text())
classes = work / 'reference-classes'
classes.mkdir(exist_ok=True)
previous = old['command']
wrapper = root / 'automation/config_matrix/reference/MultiFASEDDDRMMIOReference.scala'
sources = [Path(p) for p in previous[previous.index('-d') + 2:]] + [wrapper]
original = root / 'sims/firesim/sim/midas/src/main/scala/midas/models/dram/FASEDMemoryTimingModel.scala'
error_register_statements = [line.strip() for line in original.read_text().splitlines() if 'val rrespError = RegEnable' in line or 'val brespError = RegEnable' in line]
assert len(error_register_statements) == 2
assert all(line in wrapper.read_text() for line in error_register_statements)
command = previous[:previous.index('-d') + 1] + [str(classes)] + list(map(str, sources))
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
with (work / 'reference-scalac.log').open('w') as log:
    result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
record = dict(command=command, returncode=result.returncode, original_host_error_statements=error_register_statements, original_host_error_source_sha256=sha(original),
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    source_sha256={str(p): sha(p) for p in sources},
    classpath_sha256={p: sha(p) for p in command[command.index('-classpath') + 1].split(':')},
    scope='Complete original DDR/timing/LLC Scala sources recompiled with parameter and gated-model-clock wrapper. Unchanged dependencies use recorded jars; this is not a full SBT assembly.')
(work / 'reference-scalac.json').write_text(json.dumps(record, indent=2) + '\n')
assert result.returncode == 0
classpath = str(classes) + ':' + command[command.index('-classpath') + 1]
rows = []
for count, profile, bits in [(2, 'fcfs', 33), (4, 'frfcfs', 36), (4, 'fcfs-llc', 34), (8, 'frfcfs-llc', 36)]:
    directory = work / 'reference' / f'count{count}-{profile}-{bits}'
    directory.mkdir(parents=True, exist_ok=True)
    generate = [command[0], '-Xmx3G', '-cp', classpath, 'GenerateMultiFASEDDDRMMIOReference',
        str(directory), str(count), profile, str(bits)]
    with (directory / 'generation.log').open('w') as log:
        result = subprocess.run(generate, stdout=log, stderr=subprocess.STDOUT)
    row = dict(count=count, profile=profile, size_bits=bits, command=generate, returncode=result.returncode,
        products={str(p): sha(p) for p in directory.iterdir() if p.suffix in ['.v', '.fir', '.json']})
    (directory / 'result.json').write_text(json.dumps(row, indent=2) + '\n')
    rows.append(row)
    print(count, profile, bits, result.returncode, flush=True)
    assert result.returncode == 0
(work / 'reference-generations.json').write_text(json.dumps(rows, indent=2) + '\n')
