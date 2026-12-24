#!/usr/bin/env python3
"""Build isolated FireSim frontend epochs that observe diplomatic prototypes.

Both epochs preserve hart order when wiring trace ports. The reference disables
the original tile annotation producers; the repair redirects those producers to
the actual prototype modules. Neither changes diplomatic tile attachments.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

from frontend_overlay import overlay


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build(base, template, output):
    root = Path(__file__).resolve().parents[2]
    base, template, output = base.resolve(), template.resolve(), output.resolve()
    output.mkdir(exist_ok=False)
    helper = root / 'automation/config_matrix/reference/FireSimClonePrototypes.scala'
    source = root / 'generators/firechip/chip/src/main/scala/FireSim.scala'
    prototypes = source.with_name('FireSimClonePrototypes.scala')
    trace_source = root / 'generators/testchipip/src/main/scala/cosim/TraceIO.scala'
    protected = [root / '.classpath_cache/firechip.jar',
                 root / '.local/goldengate-circt-tests/goldengate-print-binding-test']
    inputs = {str(p): digest(p) for p in [base, template, source, prototypes, trace_source, helper] + protected}
    snapshot = output / 'source-snapshot'
    source_files = [helper, source, prototypes, trace_source, Path(__file__).resolve()]
    for path in source_files:
        saved = snapshot / path.relative_to(root)
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(path.read_bytes())
    (snapshot / 'manifest.json').write_text(json.dumps({
        'sha256': {str(path.relative_to(root)): digest(path) for path in source_files}}, indent=2) + '\n')
    # Compile the same implementation used by the normal generator build.
    patched_trace = output / 'TraceIO.scala'
    patched_trace.write_bytes(trace_source.read_bytes())
    patched = output / 'FireSim.scala'
    patched.write_bytes(source.read_bytes())
    command = json.loads(template.read_text())['command']
    command = command[:command.index('-d')]
    steps = []
    for name, sources, classpath in [
            ('reference', [helper, patched_trace], str(base)),
            ('repaired', [prototypes, patched], str(output / 'reference-classes') + ':' + str(base))]:
        classes = output / (name + '-classes')
        classes.mkdir()
        cmd = command.copy()
        cmd[cmd.index('-classpath') + 1] = classpath
        cmd += ['-d', str(classes)] + list(map(str, sources))
        with (output / (name + '-compile.log')).open('w') as log:
            run = subprocess.run(cmd, cwd=root, stdout=log, stderr=subprocess.STDOUT)
        step = {'command': cmd, 'returncode': run.returncode}
        steps.append(step)
        (output / 'compile-result.json').write_text(json.dumps({
            'steps': steps, 'input_sha256': inputs,
            'inputs_unchanged': all(digest(p) == h for p, h in inputs.items()),
            'patched_source_sha256': digest(patched),
            'ordered_trace_source_sha256': digest(patched_trace)}, indent=2) + '\n')
        assert run.returncode == 0, (output / (name + '-compile.log')).read_text()
        if name == 'reference':
            overlay(base, classes, output / 'reference.jar', output / 'reference-build.json')
        else:
            overlay(output / 'reference.jar', classes,
                    output / 'frontend.jar', output / 'frontend-build.json')
    assert all(digest(p) == h for p, h in inputs.items())
    print('Prototype-aware frontend built; target sources and existing epochs unchanged', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--compile-command', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build(args.base, args.compile_command, args.output)
