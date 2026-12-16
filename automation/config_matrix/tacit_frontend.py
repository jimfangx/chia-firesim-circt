#!/usr/bin/env python3
"""Build an isolated frontend containing the canonical Shuttle trace-context fix.

Preserve the original relative Scala paths so source-location constants do not
change. Source/hardware parity, actual native, SDK and RTL checks are separate.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

from frontend_overlay import overlay


ROOT = Path(__file__).resolve().parents[2]
SOURCES = ['generators/shuttle/src/main/scala/exu/Core.scala',
           'generators/tacit/chipyard/TacitConfigs.scala']


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def build(base, compile_command, output, source_root=ROOT, parent_inventory=None):
    base, compile_command, output, source_root = [Path(p).resolve() for p in
                                                 [base, compile_command, output, source_root]]
    if output.exists():
        raise ValueError('Choose a new frontend output directory')
    text = (source_root / SOURCES[0]).read_text()
    if text.count('io.trace_core_ingress.get.ctx := csr.io.ptbr.asid') != 1:
        raise ValueError('Canonical Shuttle source must contain its direct CSR-ASID trace context connection')
    parent = None
    if parent_inventory is not None:
        parent_inventory = Path(parent_inventory).resolve()
        parent = json.loads(parent_inventory.read_text())
        if parent['frontend_sha256'] != digest(base):
            raise ValueError('Parent inventory does not identify this frontend')
    pins = {str(p): digest(p) for p in [Path(__file__), base, compile_command,
                                      Path(__file__).with_name('frontend_overlay.py'),
                                      *[source_root / name for name in SOURCES]]}
    if parent_inventory is not None:
        pins[str(parent_inventory)] = digest(parent_inventory)
    output.mkdir(parents=True)
    source_directory = output / 'source'
    copies = []
    for name in SOURCES:
        target = source_directory / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_root / name, target)
        if digest(target) != pins[str(source_root / name)]:
            raise RuntimeError('Source copy changed bytes')
        copies.append(target)
    classes = output / 'classes'
    classes.mkdir()
    template = json.loads(compile_command.read_text())['command']
    command = template[:template.index('-d')]
    command[command.index('-classpath') + 1] = str(base)
    command += ['-d', str(classes), *map(str, copies)]
    with (output / 'scalac.log').open('w') as log:
        run = subprocess.run(command, cwd=source_directory, stdout=log, stderr=subprocess.STDOUT)
    result = dict(command=command, cwd=str(source_directory), returncode=run.returncode,
                  input_sha256=pins, inputs_unchanged=all(digest(p) == sha for p, sha in pins.items()),
                  scope='Compile exact canonical ShuttleCore and Tacit Config sources with original relative source filenames. No original source, base frontend or protected build artifact is modified.')
    (output / 'build-result.json').write_text(json.dumps(result, indent=2) + '\n')
    if run.returncode or not result['inputs_unchanged']:
        raise RuntimeError('Scala build failed or pinned inputs changed; inspect scalac.log and build-result.json')
    replacements = {p.relative_to(classes).as_posix(): p.read_bytes()
                    for p in classes.rglob('*.class')}
    roots = {name.split('$')[0].removesuffix('.class') for name in replacements}
    with zipfile.ZipFile(base) as original:
        family = {name for name in original.namelist()
                  if any(name == owner + '.class' or name.startswith(owner + '$') for owner in roots)}
        if set(replacements) != family:
            raise ValueError('Original class entry set would change')
        if any(original.read(name) != data for name, data in replacements.items()
               if name != 'shuttle/exu/ShuttleCore.class'):
            raise ValueError('Unexpected changed class outside ShuttleCore')
    frontend = output / 'frontend.jar'
    overlay(base, classes, frontend, output / 'frontend-overlay.json')
    layer = json.loads((output / 'frontend-overlay.json').read_text())
    if layer['removed_obsolete_entries']:
        raise ValueError('Original class entries would be removed')
    with zipfile.ZipFile(base) as original, zipfile.ZipFile(frontend) as new:
        if original.namelist() != new.namelist():
            raise ValueError('Original JAR entry set changed')
        changed = [name for name in original.namelist() if original.read(name) != new.read(name)]
    if set(changed) - {'shuttle/exu/ShuttleCore.class'}:
        raise ValueError('Unexpected changed class or resource entries: ' + str(changed))
    record = dict(status='built_isolated_canonical_Shuttle_trace_context_frontend',
                  base=str(base), base_sha256=pins[str(base)], frontend=str(frontend),
                  frontend_sha256=digest(frontend), changed_entries=changed,
                  input_sha256=pins, original_relative_source_paths_preserved=True,
                  scope='Only ShuttleCore.class may differ; all original resource and other class entry bytes are verified unchanged. This entry-boundary check does not establish which hardware changed inside the class. Require complete generated hardware/source parity, actual native target, SDK and RTL-consumer checks before counting any matrix cell.',
                  full_matrix_complete=False)
    if not all(digest(p) == sha for p, sha in pins.items()):
        raise RuntimeError('Pinned inputs changed during frontend construction')
    receipt = output / 'frontend-build.json'
    receipt.write_text(json.dumps(record, indent=2) + '\n')
    if parent is not None:
        parent.update(frontend=str(frontend), frontend_sha256=record['frontend_sha256'],
                      tacit_context_parent_inventory=dict(path=str(parent_inventory), sha256=digest(parent_inventory)))
        for path in [Path(__file__), *copies]:
            name = str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path)
            parent['sources'][name] = digest(path)
        parent['frontend_layer_evidence'].update({str(p): digest(p) for p in
                                                 [receipt, output / 'build-result.json', output / 'frontend-overlay.json']})
        parent['scope'] += ' Canonical Shuttle trace context source layer; all target recipes/platforms/axes retained. Each actual native/SDK/resource/RTL matrix cell and complete hardware parity remain separately required.'
        (output / 'inventory.json').write_text(json.dumps(parent, indent=2) + '\n')
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--compile-command', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--source-root', type=Path, default=ROOT)
    parser.add_argument('--parent-inventory', type=Path)
    args = parser.parse_args()
    record = build(args.base, args.compile_command, args.output, args.source_root, args.parent_inventory)
    print(record['status'], record['frontend_sha256'])


if __name__ == '__main__':
    main()
