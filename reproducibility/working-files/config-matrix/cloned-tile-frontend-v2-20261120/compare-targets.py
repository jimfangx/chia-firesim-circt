from pathlib import Path
from functools import lru_cache
import collections, hashlib, json, re

out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
record = json.loads((out / 'elaboration-results.json').read_text())
assert record['all_invocations_finished'] and record['inputs_unchanged']
assert len(record['elaborations']) == 4
assert all(digest(p) == h for p, h in record['input_sha256'].items())
for step in record['elaborations']:
    assert step['returncode'] == 0
    assert all(digest(out / step['name'] / p) == h for p, h in step['products'].items())

def collect(path):
    modules, body, instances, name = {}, None, None, None
    def flush():
        if name:
            modules[name] = {'sha256': body.hexdigest(), 'instances': instances}
    with path.open() as lines:
        for line in lines:
            match = re.match(r'^  (?:module|extmodule) (\S+)\s*:', line)
            if match:
                flush()
                name, body, instances = match[1], hashlib.sha256(), []
            if name:
                body.update(re.sub(r' @\[[^\]]*\]', '', line).encode())
                match = re.match(r'^\s+inst (\S+) of (\S+)', line)
                if match:
                    instances.append({'instance': match[1], 'module': match[2]})
    flush()
    return modules

pairs = []
for before, after, expected_cores in [('clone-reference', 'clone-repaired', 64),
                                       ('small-original', 'small-repaired', 1)]:
    a, b = [collect(out / name / 'FireSim.fir') for name in [before, after]]
    assert a == b, {
        'only_before': sorted(a.keys() - b.keys()), 'only_after': sorted(b.keys() - a.keys()),
        'changed': [n for n in a.keys() & b.keys() if a[n] != b[n]]}
    @lru_cache(None)
    def count_modules(name):
        result = collections.Counter({name: 1})
        for instance in b[name]['instances']:
            result.update(count_modules(instance['module']))
        return result
    counts = count_modules('FireSim')
    cores = {n: count for n, count in counts.items() if re.fullmatch(r'BoomTile(?:_\d+)?', n)}
    assert sum(cores.values()) == expected_cores, cores
    an_before, an_after = [json.loads((out / name / 'FireSim.anno.json').read_text()) for name in [before, after]]
    constructors = lambda xs: collections.Counter(json.dumps((x['widgetClass'], x.get('widgetConstructorKey')), sort_keys=True)
        for x in xs if 'widgetClass' in x)
    assert constructors(an_before) == constructors(an_after)
    mem = [x for x in an_after if x.get('class') == 'midas.targetutils.FirrtlMemModelAnnotation']
    fame = [x for x in an_after if x.get('class') == 'midas.targetutils.FirrtlEnableModelMultiThreadingAnnotation']
    assert mem and fame
    resolved = []
    for x in fame:
        match = re.fullmatch(r'~FireSim\|([^/]+)/([^:]+):([^/]+)', x['target'])
        assert match, x
        parent, instance, module = match.groups()
        assert {'instance': instance, 'module': module} in b[parent]['instances']
        assert re.fullmatch(r'BoomTile(?:_\d+)?', module)
        resolved.append({'target': x['target'], 'actual_instances': counts[parent]})
    assert sum(x['actual_instances'] for x in resolved) == expected_cores
    resolved_mem = []
    for x in mem:
        match = re.fullmatch(r'~FireSim\|([^>]+)>(.+)', x['target'])
        assert match, x
        module, memory = match.groups()
        assert counts[module] == expected_cores, (x, counts[module])
        resolved_mem.append({'target': x['target'], 'actual_instances': counts[module]})
    if expected_cores == 1:
        for cls in ['midas.targetutils.FirrtlMemModelAnnotation',
                    'midas.targetutils.FirrtlEnableModelMultiThreadingAnnotation']:
            assert [x for x in an_before if x.get('class') == cls] == [x for x in an_after if x.get('class') == cls]
    else:
        assert not [x for x in an_before if x.get('class') in {
            'midas.targetutils.FirrtlMemModelAnnotation', 'midas.targetutils.FirrtlEnableModelMultiThreadingAnnotation'}]
    if expected_cores == 64:
        text = (out / after / 'FireSim.fir').read_text()
        start = text.index('  module DigitalTop :')
        text = text[start:]
        end = text.find('\n  module ', 1)
        text = text if end < 0 else text[:end]
        traces = dict(re.findall(r'connect tio.traces.`(\d+)`.trace, traceNodesIn(?:_(\d+))?', text))
        clocks = dict(re.findall(r'connect tio.traces.`(\d+)`.clock, nodeIn(?:_(\d+))?\.clock', text))
        resets = dict(re.findall(r'node _tio_traces_(\d+)_reset_T = asUInt\(nodeIn(?:_(\d+))?\.reset\)', text))
        assert traces == clocks == resets
        assert {int(k): int(v or 0) for k,v in traces.items()} == {i:i for i in range(64)}
    pairs.append({'before': before, 'after': after, 'identical_module_definitions': len(a),
                  'hardware_text_normalization': 'Remove only FIRRTL source locations.',
                  'core_instances': cores, 'threading_targets': resolved,
                  'memory_targets': resolved_mem, 'bridge_constructors_identical': True,
                  'all_hardware_and_instance_hierarchy_identical': True})
result = {'status': 'passed', 'pairs': pairs,
          'input_sha256': {str(out / n / f): digest(out / n / f)
              for n in ['clone-reference', 'clone-repaired', 'small-original', 'small-repaired']
              for f in ['FireSim.fir', 'FireSim.anno.json']},
          'scope': 'Hardware and instance-hierarchy fidelity, plus annotation coverage of all64 actual clone instances; full native compilation follows separately.',
          'full_matrix_complete': False}
(out / 'target-module-comparison.json').write_text(json.dumps(result, indent=2) + '\n')
print('Clone repair fidelity: identical hardware;64 cloned and1 original BOOM core instances fully annotated.', flush=True)
