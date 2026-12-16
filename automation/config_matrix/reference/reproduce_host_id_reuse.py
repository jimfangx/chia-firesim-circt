#!/usr/bin/env python3
"""Recompile original AXI4 sources and reproduce frozen ID-reuse RTL fixtures.

The provenance receipt supplies the recorded Scala/Chisel toolchain paths and
source inputs. They must remain available and match their hashes. Outputs go to
an independent directory; checked-in references are never replaced.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provenance', type=Path, default=root /
                        'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/HostIDReuse/provenance.json')
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--case', action='append', help='Label to reproduce; default is every frozen case')
    args = parser.parse_args()
    record = json.loads(args.provenance.read_text())
    original = record['reference_build']
    assert original['returncode'] == 0
    inputs = dict(original['input_sha256'])
    for path, expected in inputs.items():
        assert sha(path) == expected, 'Recorded source/toolchain changed: ' + path
    cases = [c for c in record['cases'] if not args.case or c['label'] in args.case]
    if args.case and set(args.case) != {c['label'] for c in cases}:
        parser.error('Unknown reference case')
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    classes = out / 'classes'
    classes.mkdir(exist_ok=False)
    compile_command = original['command'].copy()
    compile_command[compile_command.index('-d') + 1] = str(classes)
    for flag in ['-cp', '-classpath']:
        for path in compile_command[compile_command.index(flag) + 1].split(':'):
            inputs.setdefault(path, sha(path))
    for option in compile_command:
        if option.startswith('-Xplugin:'):
            path = option.split(':', 1)[1]
            inputs.setdefault(path, sha(path))
    inputs.setdefault(compile_command[0], sha(compile_command[0]))
    inputs[str(Path(__file__).resolve())] = sha(__file__)
    inputs[str(args.provenance.resolve())] = sha(args.provenance)
    commands = []

    def run(command, log):
        commands.append(command)
        with log.open('w') as stream:
            subprocess.run(command, stdout=stream, stderr=subprocess.STDOUT, check=True)

    run(compile_command, out / 'compile.log')
    results = []
    for case in cases:
        directory = out / case['label']
        directory.mkdir()
        command = case['command'].copy()
        command[command.index('-cp') + 1] = (str(classes) + ':' +
            compile_command[compile_command.index('-classpath') + 1])
        command[command.index('GenerateHostIDReuseReference') + 1] = str(directory)
        run(command, directory / 'generation.log')
        reference = directory / 'HostIDReuseReference.v'
        assert sha(reference) == case['uncompressed_sha256'], case['label']
        results.append({'case': case['label'], 'rtl_sha256': sha(reference),
                        'byte_identical_to_frozen_original': True})
        print('Reproduced original reference', case['label'], flush=True)
    assert all(sha(p) == expected for p, expected in inputs.items())
    proof = {'passed': True, 'commands': commands, 'input_sha256': inputs,
             'provenance_sha256': sha(args.provenance), 'cases': results}
    (out / 'verification.json').write_text(json.dumps(proof, indent=2) + '\n')


if __name__ == '__main__':
    main()
