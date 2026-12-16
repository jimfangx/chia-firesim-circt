#!/usr/bin/env python3
"""Add faithful SPI pad/host-bridge recipes to a pinned Chipyard frontend.

Compile only the reference adapter into an immutable frontend overlay, retain
every parent inventory target, and prepend source-specific read-only/writable
recipes to the three original SPI configurations. Existing runners and source
trees are untouched. The resulting inventory works with chipyard_matrix.py.
"""
from pathlib import Path
import argparse, copy, json, subprocess
import matrix
from chipyard_matrix import verify_sources
from frontend_overlay import overlay

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'automation/config_matrix/reference/spi_flash/SPIFlashBridge.scala'
RECIPES = {
    'chipyard.LargeSPIFlashROMRocketConfig': 'configmatrix.WithReadOnlySPIFlashHostBridge',
    'chipyard.SmallSPIFlashRocketConfig': 'configmatrix.WithWritableSPIFlashHostBridge',
    'chipyard.ManyPeripheralsRocketConfig': 'configmatrix.WithReadOnlySPIFlashHostBridge',
}

def build(args):
    manifest = copy.deepcopy(json.loads(args.parent_inventory.read_text()))
    verify_sources(manifest)
    base = Path(manifest['frontend'])
    assert matrix.digest(base) == manifest['frontend_sha256']
    cache = args.scala_cache.resolve()
    boot = ':'.join(str(cache / 'org/scala-lang' / p / '2.13.10' / (p + '-2.13.10.jar'))
                    for p in ['scala-compiler', 'scala-library', 'scala-reflect'])
    plugin = cache / 'org/chipsalliance/chisel-plugin_2.13.10/6.7.0/chisel-plugin_2.13.10-6.7.0.jar'
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    classes = out / 'classes'
    classes.mkdir()
    pins = {str(p.resolve()): matrix.digest(p) for p in [SOURCE, Path(__file__), args.parent_inventory, base, plugin]}
    cmd = [manifest['java'], '-Xmx2G', '-cp', boot, 'scala.tools.nsc.Main', '-classpath', str(base),
           '-Xplugin:' + str(plugin), '-d', str(classes), str(SOURCE)]
    with (out / 'scalac.log').open('w') as log:
        result = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    assert all(matrix.digest(p) == h for p, h in pins.items())
    matrix.write_json(out / 'build-result.json', {'returncode': result.returncode, 'command': cmd,
        'input_sha256': pins, 'inputs_unchanged': True})
    if result.returncode:
        raise RuntimeError('SPI adapter compilation failed: ' + str(out / 'scalac.log'))
    overlay(base, classes, out / 'frontend.jar', out / 'frontend-build.json')
    layer = json.loads((out / 'frontend-build.json').read_text())
    changes = {}
    for target in manifest['targets']:
        adapter = RECIPES.get(target['name'])
        if adapter is None:
            continue
        assert not any('SPIFlashHostBridge' in c for c in target['configs']), 'Parent already has an SPI adapter'
        before = target['configs']
        target['configs'] = [adapter] + before
        target['adaptation'] += (' Preserve original SPI controller and target clocks; replace analog pad boundary with source-backed digital pin exchange on the existing single PeekPoke controller. Original readOnly/capacity/image semantics and per-cycle host coordinator are required.')
        changes[target['name']] = {'before': before, 'after': target['configs']}
    assert set(changes) == set(RECIPES), 'Parent lacks an original SPI target'
    manifest['sources'][str(SOURCE.relative_to(ROOT))] = matrix.digest(SOURCE)
    manifest['sources'][str(Path(__file__).resolve().relative_to(ROOT))] = matrix.digest(__file__)
    manifest.update(frontend=layer['frontend'], frontend_sha256=layer['frontend_sha256'],
        parent_inventory={'path': str(args.parent_inventory.resolve()), 'sha256': matrix.digest(args.parent_inventory)})
    manifest['frontend_layer_evidence'].update({str(p): matrix.digest(p) for p in [out / 'frontend-build.json', out / 'build-result.json']})
    manifest['source_specific_adaptations'].update(changes)
    manifest['scope'] += ' Original SPI pad/host recipes; every parent target retained. New frontend epoch requires native/SDK/source-fidelity validation.'
    matrix.write_json(out / 'inventory.json', manifest)
    print(json.dumps({'frontend': layer['frontend'], 'retained_targets': len(manifest['targets']),
                      'adapted_targets': sorted(changes), 'full_matrix_complete': False}))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--parent-inventory', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--scala-cache', type=Path,
                   default=Path('/home/ubuntu/.cache/coursier/v1/https/repo1.maven.org/maven2'))
    build(p.parse_args())

if __name__ == '__main__':
    main()
