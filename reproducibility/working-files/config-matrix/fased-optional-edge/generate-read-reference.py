from pathlib import Path
import hashlib, json, subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent / 'read-reference'
out.mkdir(exist_ok=True)
assert not (out / 'reference-generation.json').exists()
previous = root / '.local/config-matrix/fased-read-translation'
receipt = json.loads((previous / 'reference-scalac-single-entry.json').read_text())
assert receipt['returncode'] == 0
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert all(digest(root / p) == h for p, h in receipt['source_sha256'].items())
command = receipt['command']
classes = Path(command[command.index('-d') + 1])
assert all(digest(classes / p) == h for p, h in receipt['class_sha256'].items())
classpath = str(classes) + ':' + command[command.index('-classpath') + 1]
rows = []
for capacity, reuse in [(16, 16), (32, 32), (1, 16)]:
    case = f'p{capacity}-b256-r{reuse}-d64'
    directory = out / ('source-' + case)
    directory.mkdir()
    args = [command[0], '-Xmx2G', '-cp', classpath, 'GenerateFASEDReadEgressReference',
            str(directory), '64', str(capacity), '256', str(reuse)]
    with (directory / 'generation.log').open('w') as log:
        run = subprocess.run(args, cwd=root, stdout=log, stderr=subprocess.STDOUT)
    assert run.returncode == 0, (directory / 'generation.log').read_text()[-4000:]
    rows.append({'capacity': capacity, 'data_bits': 64, 'read_beats': 256, 'id_reuse': reuse,
                 'command': args, 'returncode': run.returncode,
                 'products': {p.name: digest(p) for p in directory.iterdir() if p.is_file()}})
    print('Original ReadEgress256-beat reference', case, 'generated', flush=True)
manifest = {'source_sha256': receipt['source_sha256'], 'rows': rows,
            'scope': 'Original current EgressUnit/Lib source: default optional-edge16/32 geometries, plus maxFlight1 without reducing16-fold per-ID bound.',
            'source_compile_receipt': str(previous / 'reference-scalac-single-entry.json'),
            'source_compile_receipt_sha256': digest(previous / 'reference-scalac-single-entry.json')}
(out / 'reference-generation.json').write_text(json.dumps(manifest, indent=2) + '\n')
