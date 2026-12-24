from pathlib import Path
import hashlib, itertools, json, subprocess
root = Path.cwd(); work = root / '.local/config-matrix/ddr-organizations'
build = json.loads((work / 'reference-scalac.json').read_text())
cp = str(work / 'reference-classes') + ':' + build['command'][build['command'].index('-classpath') + 1]
java = [str(root / '.conda-env/lib/jvm/bin/java'), '-Xmx3G', '-cp', cp]
cases = []
for bits in [33, 34, 36]:
    cases.append(('bank-' + str(bits), 'GenerateDRAMBankReference', [str(bits)]))
for bits, scheduler, llc in itertools.product([33, 34, 36], ['fcfs', 'frfcfs'], [False, True]):
    name = f'programming-{bits}-{scheduler}' + ('-llc' if llc else '')
    cases.append((name, 'GenerateDRAMOrganizationProgrammingReference', [str(bits), scheduler, str(llc).lower()]))
for bits, scheduler in itertools.product([33, 34, 36], ['fcfs', 'frfcfs']):
    cases.append((f'timing-{bits}-{scheduler}', 'GenerateDRAMOrganizationReference', [str(bits), scheduler, 'false']))
cases.append(('legacy-fcfs-llc', 'GenerateFCFSLLCProgrammingReference', []))
for flight in [1, 10, 16, 20, 31, 32, 64, 1024]:
    cases.append((f'legacy-lbp32-flight{flight}', 'GenerateLatencyPipeLimitsReference', ['32', str(flight)]))
rows = []
for name, generator, args in cases:
    directory = work / 'source' / name
    directory.mkdir(parents=True, exist_ok=True)
    command = java + [generator, str(directory)] + args
    with (directory / 'generate.log').open('w') as log:
        result = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=240)
    row = {'name': name, 'command': command, 'returncode': result.returncode,
           'products': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()
                        if p.suffix in ['.v', '.fir', '.json']}}
    (directory / 'result.json').write_text(json.dumps(row, indent=2) + '\n')
    rows.append(row)
    print(name, result.returncode, flush=True)
    if result.returncode:
        print((directory / 'generate.log').read_text()[-3500:], flush=True)
        break
(work / 'reference-generations.json').write_text(json.dumps(rows, indent=2) + '\n')
assert len(rows) == len(cases) and all(row['returncode'] == 0 for row in rows)
