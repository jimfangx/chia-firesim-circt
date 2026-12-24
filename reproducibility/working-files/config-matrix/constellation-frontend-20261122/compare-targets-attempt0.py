from pathlib import Path
import hashlib, json, re

out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
locations = re.compile(r' @\[[^\]]*\]')
module_re = re.compile(r'^  (?:module|extmodule)\s+(\w+)\s*:')
instance_re = re.compile(r'^    inst (\S+) of (\S+)')

def collect(path):
    modules, current = {}, None
    for raw in path.read_text().splitlines(keepends=True):
        line = locations.sub('', raw)
        match = module_re.match(line)
        if match:
            current = match[1]
            assert current not in modules
            modules[current] = {'lines': [], 'instances': []}
        if current:
            modules[current]['lines'].append(line)
            if match := instance_re.match(line):
                modules[current]['instances'].append(match[2])
    return modules

def reachable(modules, name):
    result, queue = set(), [name]
    while queue:
        current = queue.pop()
        assert current in modules
        if current in result:
            continue
        result.add(current)
        queue.extend(modules[current]['instances'])
    return result

receipt = json.loads((out / 'elaboration-results.json').read_text())
assert receipt['all_invocations_finished']
assert all(digest(p) == h for p, h in receipt['input_sha256'].items())
record = {'status': 'passed', 'families': [], 'full_matrix_complete': False,
          'elaboration_receipt_sha256': digest(out / 'elaboration-results.json')}
for family, original in [('native', 'TestHarness'), ('tl', 'TLTestHarness'), ('axi4', 'AXI4TestHarness')]:
    before, after = [out / (family + '-' + mode) / 'FireSim.fir' for mode in ['original', 'firesim']]
    a, b = collect(before), collect(after)
    ra, rb = reachable(a, original), reachable(b, original)
    assert ra == rb
    mismatches = [n for n in ra if a[n] != b[n]]
    assert not mismatches, (family, mismatches)
    lines = {locations.sub('', l).strip() for l in after.read_text().splitlines()}
    expected = ['inst dut of ' + original,
                'connect dut.clock, clockBridge.clocks[0]',
                'connect dut.reset, resetBridge.reset',
                'connect bridge.success, dut.io.success',
                'connect bridge.clock, clockBridge.clocks[0]',
                'connect resetBridge.clock, clockBridge.clocks[0]']
    assert set(expected) <= lines, (family, set(expected) - lines)
    annotations = json.loads(after.with_name('FireSim.anno.json').read_text())
    widgets = [a for a in annotations if 'widgetClass' in a]
    assert len(widgets) == 4
    assert sorted(a['widgetClass'] for a in widgets) == sorted([
        'midas.widgets.ClockBridgeModule', 'midas.widgets.ResetPulseBridgeModule',
        'midas.widgets.PeekPokeBridgeModule', 'firechip.goldengateimplementations.GroundTestBridgeModule'])
    clocks = next(a for a in widgets if a['widgetClass'] == 'midas.widgets.ClockBridgeModule')
    assert clocks['widgetConstructorKey']['clocks'] == [{'name': 'base', 'multiplier': 1, 'divisor': 1}]
    original_assertions = sum(sum('assert(' in l or 'assert(' in l.replace(' ', '') for l in a[n]['lines']) for n in ra)
    record['families'].append({'family': family, 'identical_reachable_target_definitions': len(ra),
                               'source_assert_statements_retained': original_assertions,
                               'module_sha256': {n: hashlib.sha256(''.join(a[n]['lines']).encode()).hexdigest() for n in sorted(ra)},
                               'source_harness_connections': expected,
                               'input_sha256': {str(p): digest(p) for p in [before, after, after.with_name('FireSim.anno.json')]}})
record['scope'] = 'Three original standalone target harnesses versus bridge wrappers. Every reachable target definition is byte-identical after removing only source locations. Original traffic, assertions, plusargs, topology, and success reduction retained. No native compiler or RTL behavioral equivalence claim.'
(out / 'target-module-comparison.json').write_text(json.dumps(record, indent=2) + '\n')
print([(c['family'], c['identical_reachable_target_definitions']) for c in record['families']], flush=True)
