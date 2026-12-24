#!/usr/bin/env python3
"""Build an immutable frontend with original-source DebugROB host-shim recipes.

Only five original DPI DebugROB targets receive the recipe. The original
DebugROB classes/resources and every other parent target remain available.
A source/sink-wiring-capable CIRCT compiler and a single-cycle source-backed
host coordinator are required. Native compilation/SDK checks alone do not
establish runtime support. No existing source, frontend or inventory is edited.
"""
from pathlib import Path
import argparse
import copy
import json
import re
import subprocess

import matrix
from chipyard_matrix import verify_sources
from eligibility import REVIEWED_SOURCES
from frontend_overlay import overlay

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'automation/config_matrix/reference/debug_rob/DebugROBHostBridge.scala'
TARGETS = {
    'chipyard.ShuttleCosimConfig', 'chipyard.Shuttle3WideCosimConfig',
    'chipyard.dmiShuttleCosimConfig', 'chipyard.GENV256D128ShuttleCosimConfig',
    'chipyard.MINV128D64RocketCosimConfig',
}


def sources(directory):
    original = ROOT / 'generators/rocket-chip/src/main/scala/rocket/DebugROB.scala'
    for name, expected in REVIEWED_SOURCES.items():
        if matrix.digest(ROOT / name) != expected:
            raise ValueError('Reviewed DebugROB source changed: ' + name)
    text = original.read_text()
    start = text.index('object DebugROB {')
    end = text.index('\nclass TaggedInstruction', start)
    factory = text[start:end]
    calls = {
        'pushTrace': 'configmatrix.SourceDebugROBHardware.pushTrace(clock, reset, hartid, trace, should_wb, has_wb, wb_tag)',
        'pushWb': 'configmatrix.SourceDebugROBHardware.pushWb(clock, reset, hartid, valid, tag, data)',
        'popTrace': 'configmatrix.SourceDebugROBHardware.popTrace(clock, reset, hartid)',
    }
    for name, call in calls.items():
        match = re.search(r'  def ' + name + r'\([\s\S]*?\)\(implicit p: Parameters\)(?:: [^{]+)? = \{', factory)
        assert match, name
        body_start = match.end()
        position, depth = body_start, 1
        while depth:
            if factory[position] == '{':
                depth += 1
            elif factory[position] == '}':
                depth -= 1
            position += 1
        body = factory[body_start:position - 1]
        factory = (factory[:body_start] + '\n    if (p(configmatrix.SourceDebugROBEnabled)) {\n      ' +
                   call + '\n    } else {' + body + '\n    }\n  ' + factory[position - 1:])
    (directory / 'DebugROB.scala').write_text(text[:start] + factory + text[end:])
    fire_source = ROOT / 'generators/firechip/chip/src/main/scala/FireSim.scala'
    text = fire_source.read_text()
    marker = '  var featureReset: Option[Bool] = None'
    assert text.count(marker) == 1
    text = text.replace(marker, marker + '\n  var sourceModelReferenceClock: Option[Clock] = None')
    marker = '    val clockBridge = Module(new RationalClockBridge(ratClocks.map(_._1)))'
    assert text.count(marker) == 1
    text = text.replace(marker, '    sourceModelReferenceClock = Some(instantiatedClocks(pllConfig.referenceFreqMHz.toInt)._1)\n' + marker)
    marker = '  lazy val peekPokeBridge = PeekPokeBridge(harnessBinderClock, dummy, peekPokeSignals.toSeq: _*)'
    assert text.count(marker) == 1
    text = text.replace(marker, '''  lazy val peekPokeBridge = {
    val stepClock = if (p(configmatrix.SourceDebugROBEnabled))
      harnessClockInstantiator.asInstanceOf[FireSimClockBridgeInstantiator].sourceModelReferenceClock.get
    else harnessBinderClock
    PeekPokeBridge(stepClock, dummy, peekPokeSignals.toSeq: _*)
  }''')
    (directory / 'FireSim.scala').write_text(text)
    prototypes = fire_source.with_name('FireSimClonePrototypes.scala')
    (directory / prototypes.name).write_text(prototypes.read_text())
    (directory / REFERENCE.name).write_text(REFERENCE.read_text())
    return [original, fire_source, prototypes] + [ROOT / name for name in REVIEWED_SOURCES]


def build(args):
    manifest = copy.deepcopy(json.loads(args.parent_inventory.read_text()))
    verify_sources(manifest)
    base = Path(manifest['frontend'])
    assert matrix.digest(base) == manifest['frontend_sha256']
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    source = out / 'source'
    source.mkdir()
    originals = sources(source)
    classes = out / 'classes'
    classes.mkdir()
    cache = args.scala_cache.resolve()
    boot = ':'.join(str(cache / 'org/scala-lang' / name / '2.13.10' / (name + '-2.13.10.jar'))
                    for name in ['scala-compiler', 'scala-library', 'scala-reflect'])
    plugin = cache / 'org/chipsalliance/chisel-plugin_2.13.10/6.7.0/chisel-plugin_2.13.10-6.7.0.jar'
    files = [Path(__file__), REFERENCE, args.parent_inventory.resolve(), base, plugin,
             *originals, *sorted(source.glob('*.scala'))]
    pins = {str(p): matrix.digest(p) for p in files}
    cmd = [manifest['java'], '-Xmx2G', '-cp', boot, 'scala.tools.nsc.Main', '-classpath', str(base),
           '-Xplugin:' + str(plugin), '-d', str(classes), *map(str, sorted(source.glob('*.scala')))]
    with (out / 'scalac.log').open('w') as log:
        result = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    assert all(matrix.digest(p) == h for p, h in pins.items())
    matrix.write_json(out / 'build-result.json', {'returncode': result.returncode, 'command': cmd,
        'input_sha256': pins, 'inputs_unchanged': True})
    if result.returncode:
        raise RuntimeError('DebugROB adapter compilation failed: ' + str(out / 'scalac.log'))
    overlay(base, classes, out / 'frontend.jar', out / 'frontend-build.json')
    layer = json.loads((out / 'frontend-build.json').read_text())
    changes = {}
    for target in manifest['targets']:
        if target['name'] not in TARGETS:
            continue
        before = target['configs']
        assert 'configmatrix.WithSourceDebugROBHostBridge' not in before
        target['configs'] = ['configmatrix.WithSourceDebugROBHostBridge'] + before
        target['adaptation'] += (' Source-backed DebugROB host-shim contract: original trace/WB inputs captured '
            'on their clocks, native unreset pop registers retained, original CPP falling-edge callbacks '
            'required in the host, fastest-reference PeekPoke stepping. Source/native protocol and host '
            'coordinator validation remain separate from compiler/SDK checks.')
        changes[target['name']] = {'before': before, 'after': target['configs']}
    assert set(changes) == TARGETS
    for path in files:
        if path.suffix in ('.scala', '.py') and path.is_relative_to(ROOT):
            manifest['sources'][str(path.relative_to(ROOT))] = matrix.digest(path)
    manifest.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'],
        parent_inventory={'path': str(args.parent_inventory.resolve()), 'sha256': matrix.digest(args.parent_inventory)})
    manifest['frontend_layer_evidence'].update({str(p): matrix.digest(p) for p in [out / 'frontend-build.json', out / 'build-result.json']})
    manifest['source_specific_adaptations'].update(changes)
    manifest['scope'] += (' Conditional factory dispatch for five original DPI DebugROB targets; every parent '
        'record retained. Requires native legacy source/sink wiring and a faithful source-backed host '
        'coordinator; source-shim transport/runtime support is not established by this inventory.')
    matrix.write_json(out / 'inventory.json', manifest)
    print(json.dumps({'frontend': layer['frontend'], 'retained_targets': len(manifest['targets']),
                      'adapted_targets': sorted(changes), 'runtime_support_complete': False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parent-inventory', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scala-cache', type=Path,
                        default=Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2'))
    build(parser.parse_args())


if __name__ == '__main__':
    main()
