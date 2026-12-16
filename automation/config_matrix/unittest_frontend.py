#!/usr/bin/env python3
"""Build an isolated original-source-verified standalone UnitTest frontend.

Original unit-test classes are recompiled only for byte comparison. The final
JAR overlays only the FireSim harness; it never replaces parent test hardware.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

from frontend_overlay import overlay

ROOT = Path(__file__).resolve().parents[2]


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def build(args):
    base = args.base.resolve()
    compiler = args.compile_command.resolve()
    command = json.loads(compiler.read_text())['command']
    prefix = command[:command.index('-d')]
    prefix[prefix.index('-classpath') + 1] = str(base)
    sources = sorted((ROOT / 'generators/rocket-chip/src/main/scala/unittest').glob('*.scala'))
    sources += sorted((ROOT / 'generators/chipyard/src/main/scala/unittest').glob('*.scala'))
    if not sources:
        raise ValueError('Original unit-test source files were not found')
    helper = ROOT / 'automation/config_matrix/reference/UnitTestFireSimHarness.scala'
    protected = [p for p in [ROOT / '.classpath_cache/firechip.jar',
                 ROOT / '.local/goldengate-circt-tests/goldengate-print-binding-test'] if p.is_file()]
    pins = {str(p): digest(p) for p in sources + [base, compiler, helper, Path(__file__).resolve()] + protected}
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    for source in sources + [helper]:
        copy = out / 'source-snapshot' / source.relative_to(ROOT)
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(source.read_bytes())
    record = {'input_sha256': pins, 'commands': [], 'all_invocations_finished': False,
              'scope': 'Original source classes recompiled for exact byte comparison; only a source-preserving FireSim harness is overlaid. Parent frontend, original Scala and protected artifacts remain unchanged.'}
    for name, selected in [('current-source', sources), ('bridge', [helper])]:
        classes = out / name
        classes.mkdir()
        invocation = prefix + ['-d', str(classes)] + list(map(str, selected))
        print('Original unit-test frontend compilation starting', name, flush=True)
        with (out / (name + '.log')).open('w') as log:
            run = subprocess.run(invocation, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
        record['commands'].append({'name': name, 'command': invocation, 'returncode': run.returncode})
        record['inputs_unchanged'] = all(digest(p) == sha for p, sha in pins.items())
        record['returncode'] = run.returncode
        write(out / 'build-result.json', record)
        if not record['inputs_unchanged']:
            raise ValueError('Input changed during compilation')
        if run.returncode:
            raise SystemExit(run.returncode)
        if name == 'current-source':
            with zipfile.ZipFile(base) as jar:
                matches = {str(p.relative_to(classes)): p.read_bytes() == jar.read(str(p.relative_to(classes)))
                           for p in classes.rglob('*.class')}
            record.update(current_source_class_matches=matches, current_source_classes=len(matches),
                          current_source_byte_identical_classes=sum(matches.values()))
            write(out / 'source-class-check.json', record)
            if not matches or not all(matches.values()):
                record['returncode'] = 1
                write(out / 'build-result.json', record)
                raise ValueError('Current original source differs from the parent frontend; review and rebuild the parent before adding its wrapper')
    record.update(returncode=0, all_invocations_finished=True)
    write(out / 'build-result.json', record)
    overlay(base, out / 'bridge', out / 'frontend.jar', out / 'frontend-build.json')
    print('Original-source-verified unit-test frontend published:', out, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--compile-command', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    build(parser.parse_args())


if __name__ == '__main__':
    main()
