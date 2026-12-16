#!/usr/bin/env python3
"""Build immutable standalone-adapter frontends without changing active sources.

Compile the original custom ChipTop with only its stale unused map key repaired,
plus source-preserving standalone UART-TSI and LLC tieoff compositions. A separate
reference disables only that unused Scala lookup for hardware comparisons.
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
    output.mkdir(parents=True, exist_ok=False)
    original = root / 'generators/chipyard/src/main/scala/example/CustomChipTop.scala'
    helpers = [root / 'automation/config_matrix/reference' / name for name in
               ['StandaloneUARTTSIFireSimAdapters.scala', 'StandaloneLLCChipletFireSimAdapters.scala']]
    protected = [root / '.classpath_cache/firechip.jar',
                 root / '.local/goldengate-circt-tests/goldengate-print-binding-test']
    inputs = {str(p): digest(p) for p in [base, template, original, Path(__file__)] + helpers + protected}
    assert inputs[str(protected[0])] == '77bb12932bdcda5a4f0bad23949ffb7143b1897b405d841e1ff00de891862499'
    snapshot = output / 'source-snapshot'
    for source in [original, Path(__file__)] + helpers:
        saved = snapshot / source.relative_to(root)
        saved.parent.mkdir(parents=True, exist_ok=True)
        saved.write_bytes(source.read_bytes())
    text = original.read_text()
    stale = 'val serialTLIOCells = iocellMap("interface testchipip.CanHavePeripheryTLSerial")'
    repaired = 'val serialTLIOCells = iocellMap(classOf[testchipip.serdes.CanHavePeripheryTLSerial].toString)'
    assert text.count('serialTLIOCells') == 1, 'Review whether the source lookup is still otherwise unused'
    if text.count(stale) == 1:
        fixed, changed = text.replace(stale, repaired), True
    elif text.count(repaired) == 1:
        fixed, changed = text, False
    else:
        raise ValueError('Review changed custom ChipTop lookup before adapting')
    reference = fixed.replace(repaired, 'val serialTLIOCells = ()')
    command_template = json.loads(template.read_text())['command']
    command_template = command_template[:command_template.index('-d')]
    for variant, content in [('reference', reference), ('repaired', fixed)]:
        directory = output / variant
        directory.mkdir()
        source_directory = directory / 'source'
        source_directory.mkdir()
        source = source_directory / 'CustomChipTop.scala'
        source.write_text(content)
        classes = directory / 'classes'
        classes.mkdir()
        command = command_template.copy()
        command[command.index('-classpath') + 1] = str(base)
        command += ['-d', str(classes), str(source)] + list(map(str, helpers))
        with (directory / 'compile.log').open('w') as log:
            run = subprocess.run(command, cwd=root, stdout=log, stderr=subprocess.STDOUT)
        pins = dict(inputs, **{str(source): digest(source)})
        result = {'command': command, 'returncode': run.returncode, 'input_sha256': pins,
                  'inputs_unchanged': all(digest(p) == h for p, h in pins.items()),
                  'source_map_key_repair_needed': changed,
                  'scope': 'Only an unused Scala lookup differs between original/repaired/reference custom ChipTop source. Original hardware statements and custom IO factory retained. Standalone UART-TSI exposes raw UART on the source sampling clock; LLC uses the original source tieoff binder through a public no-argument wrapper. Full source/native/SDK verification is separate.'}
        (directory / 'build-result.json').write_text(json.dumps(result, indent=2) + '\n')
        assert run.returncode == 0, (directory / 'compile.log').read_text()
        assert result['inputs_unchanged']
        overlay(base, classes, directory / 'frontend.jar', directory / 'frontend-build.json')
        print('Standalone frontend built', variant, flush=True)
    assert all(digest(p) == h for p, h in inputs.items())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, required=True)
    parser.add_argument('--compile-command', type=Path, required=True,
                        help='JSON containing a pinned Scala compiler invocation; flags before -d are reused')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    build(args.base, args.compile_command, args.output)
