#!/usr/bin/env python3
"""Build an isolated FireSim frontend for the nine original NoCEval targets.

No original source or active inventory is edited. The original traffic model
remains available behind a default-false dispatch; new shims require the
literal host source and its checked positive-edge coordinator. Source/native
protocol and full-network differential proofs are separate from compilation.
"""
import argparse
import copy
import json
import math
from pathlib import Path
import subprocess

from chipyard_matrix import verify_sources
from frontend_overlay import overlay
from matrix import digest, write_json

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'automation/config_matrix/reference/NoCEvalHostBridge.scala'
TARGETS = {'constellation.test.EvalTestConfig%02d' % i for i in range(9)}
REVIEWED = {
    'generators/constellation/src/main/scala/test/TrafficEvalHarness.scala':
        'f32091f125f9b71323e1c0da11e53a12ce14cb571a4d9096fd9479ce702d5102',
    'generators/constellation/src/main/resources/vsrc/TrafficEval.v':
        '83d5d19f7a5125bc7a95e218a8326122e9159b78fc4d142715ad67f04eab1e4b',
    'generators/constellation/src/main/resources/csrc/TrafficEval.cpp':
        '2ee05e9d4d5f265baa23deccfb45f104b2de3c7fef18843f9371f494c4d2d433',
    'generators/constellation/src/main/resources/csrc/TrafficEval.h':
        'fb24b6b2cb9dc8f375dc23b19bffed2cd890558e271c1e89f4941b01ecfa0239',
    'generators/constellation/src/main/resources/csrc/netrace/netrace.c':
        '3f331e08cb1b84ceeb538930a7c1eff2736ca347ad3cb27994e802cb4928d66a',
}


def sources(output):
    for name, expected in REVIEWED.items():
        assert digest(ROOT / name) == expected, 'Reviewed NoCEval source changed: ' + name
    original = ROOT / 'generators/constellation/src/main/scala/test/TrafficEvalHarness.scala'
    text = original.read_text()
    for kind in ['Ingress', 'Egress']:
        start = text.index('class TrafficEval' + kind + '(')
        end = text.index('\n}\n', start) + 3
        block = text[start:end]
        marker = '    with HasBlackBoxResource {'
        assert block.count(marker) == 1
        block = block.replace(marker, '    with HasBlackBoxResource with configmatrix.NoCEval' + kind + 'Like {')
        begin = block.index('  val io = IO(new Bundle {')
        finish = block.index('  })', begin) + len('  })')
        block = block[:begin] + '  val io = IO(new configmatrix.NoCEval' + kind + 'IO)' + block[finish:]
        text = text[:start] + block + text[end:]
    for kind, variable in [('Ingress', 'ingress'), ('Egress', 'egress')]:
        marker = '    val ' + variable + ' = Module(new TrafficEval' + kind + '(i, configStr))'
        assert text.count(marker) == 1
        replacement = ('    val ' + variable + ': chisel3.experimental.BaseModule with configmatrix.NoCEval' +
                       kind + 'Like = if (p(configmatrix.SourceNoCEvalEnabled)) {\n' +
                       '      Module(new configmatrix.SourceNoCEval' + kind + '(i, configStr))\n' +
                       '    } else { Module(new TrafficEval' + kind + '(i, configStr)) }')
        text = text.replace(marker, replacement)
    (output / original.name).write_text(text)
    (output / REFERENCE.name).write_bytes(REFERENCE.read_bytes())


def build(args):
    manifest = copy.deepcopy(json.loads(args.parent_inventory.read_text()))
    verify_sources(manifest)
    assert all(digest(ROOT / p) == h for p, h in manifest['standalone_source_inputs'].items())
    base = Path(manifest['frontend'])
    assert digest(base) == manifest['frontend_sha256']
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = out / 'source'
    source.mkdir()
    sources(source)
    classes = out / 'classes'
    classes.mkdir()
    cache = args.scala_cache.resolve()
    boot = ':'.join(str(cache / 'org/scala-lang' / name / '2.13.10' / (name + '-2.13.10.jar'))
                    for name in ['scala-compiler', 'scala-library', 'scala-reflect'])
    plugin = cache / 'org/chipsalliance/chisel-plugin_2.13.10/6.7.0/chisel-plugin_2.13.10-6.7.0.jar'
    files = [Path(__file__), REFERENCE, args.parent_inventory.resolve(), base, plugin]
    files += [ROOT / name for name in REVIEWED] + sorted(source.glob('*.scala'))
    pins = {str(p): digest(p) for p in files}
    command = [manifest['java'], '-Xmx2G', '-cp', boot, 'scala.tools.nsc.Main', '-classpath', str(base),
               '-Xplugin:' + str(plugin), '-d', str(classes), *map(str, sorted(source.glob('*.scala')))]
    with (out / 'scalac.log').open('w') as log:
        result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    assert all(digest(p) == h for p, h in pins.items())
    write_json(out / 'build-result.json', {'returncode': result.returncode, 'command': command,
               'input_sha256': pins, 'inputs_unchanged': True})
    if result.returncode:
        raise RuntimeError('NoCEval frontend build failed: ' + str(out / 'scalac.log'))
    overlay(base, classes, out / 'frontend.jar', out / 'frontend-build.json')
    layer = json.loads((out / 'frontend-build.json').read_text())
    changes = {}
    for row in manifest['targets']:
        if row['name'] not in TARGETS:
            continue
        assert row['family'] == 'eval' and row['configs'] == [row['name']]
        changes[row['name']] = {'before_top': row['standalone_top_module'], 'original_configs': row['configs']}
        row.update(standalone_top_module='configmatrix.SourceNoCEvalFireSimHarness', eligibility='candidate',
                   reason='Original NoC, flow/pipe queues, traffic config and success/fatal checks retained. '
                          'DPI endpoints use explicit source-backed request/registered-response shims. '
                          'Requires native legacy wiring and a checked literal positive-edge host coordinator; '
                          'native/SDK compilation does not establish source timing or full-network equivalence.')
    assert set(changes) == TARGETS
    manifest.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'],
                    parent_inventory={'path': str(args.parent_inventory.resolve()), 'sha256': digest(args.parent_inventory)})
    for p in [Path(__file__).resolve(), REFERENCE, *sorted(source.glob('*.scala'))]:
        key = str(p.relative_to(ROOT))
        # The unchanged standalone runner compares sources() exactly with
        # this declaration-source set. It separately checks every overlay
        # dependency in standalone_source_inputs before calling that runner.
        manifest['standalone_source_inputs'][key] = digest(p)
    manifest.setdefault('frontend_layer_evidence', {}).update(
        {str(p): digest(p) for p in [out / 'build-result.json', out / 'frontend-build.json']})
    manifest['noceval_source_adaptations'] = changes
    manifest['scope'] += (' Nine original NoCEval compositions now have source-backed shim recipes and '
                          'a one-domain 1:1 FireSim wrapper. Original traffic/parameters retained; '
                          'source protocol, full-network equivalence and complete crossbar remain unproven.')
    manifest['planned_rows'] = len(manifest['targets']) * len(manifest['platforms']) * math.prod(
        len(values) for values in manifest['axes'].values())
    write_json(out / 'inventory.json', manifest)
    print(json.dumps({'frontend': layer['frontend'], 'retained_targets': len(manifest['targets']),
                      'adapted_targets': sorted(changes), 'runtime_support_complete': False}))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent-inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scala-cache', type=Path,
                        default=Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2'))
    build(parser.parse_args())
