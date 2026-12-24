"""Compare every original FP16 hardware definition and annotation, streaming IR."""
from pathlib import Path
import collections
import hashlib
import json
import re
import time

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
load = lambda p: json.loads(Path(p).read_text())


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


old = base / 'current-source-remaining-baseline-20261120/inputs/b679d71d0d3374f1057b64ec2cea933a77b459bfe2c926035e9adef3594f1624'
original = load(old / 'result.json')
assert original['status'] == 'elaborated' and original['target'] == 'chipyard.RadianceFP16ClusterConfig'
record = dict(status='waiting_for_original_FP16_current_elaboration', target=original['target'],
              scope='Complete original FP16 Radiance module/extmodule bodies and annotation multiset, allowing only explicit private precision/dimension ABI renames, quote-aware source-location metadata removal, exact unchanged TensorDPU assertion source-line pointer shift, target directory relocation and two previously independently validated resource substitutions. Additionally admit the explicitly proved bijective trace observer enumeration change in DigitalTop/RadianceCluster, with payload, clock and reset coupled for every lane. All nine trace observers and their exact ABIs remain; numeric host trace stream ordering changes. No compute, memory, operations, constants, types, state, clock domain or workload changes admitted. Native/SDK/resources/fullRTL/runtime/otherplatform/options and wholematrix remain separate.',
              full_matrix_complete=False)
proofpath = out / 'original-fidelity-v3-verification.json'
assert not proofpath.exists()


def save():
    proofpath.write_text(json.dumps(record, indent=2) + '\n')


save()
while True:
    paths = list(out.glob('inputs/*/result.json'))
    assert len(paths) <= 1
    if paths:
        current = load(paths[0])
        if current['status'] == 'elaboration_failed':
            record['status'] = 'not_verified_current_FP16_elaboration_failed'
            save()
            raise SystemExit(1)
        if current['status'] == 'elaborated':
            break
    time.sleep(5)
new = paths[0].parent
assert current['target'] == original['target'] and current['configs'] == original['configs']
pins = {str(p): digest(p) for p in [Path(__file__), out / 'original-fidelity-verification.json', out / 'fidelity.log', out / 'original-fidelity-v2-verification.json', out / 'fidelity-v2.log', old / 'result.json', new / 'result.json', root / 'generators/testchipip/src/main/scala/cosim/TraceIO.scala', root / 'generators/rocket-chip/src/main/scala/subsystem/HasHierarchicalElements.scala', root / 'generators/rocket-chip/src/main/scala/subsystem/Cluster.scala', root / 'generators/firechip/chip/src/main/scala/BridgeBinders.scala']}
for directory, receipt in [(old, original), (new, current)]:
    for name, sha in receipt['products'].items():
        assert digest(directory / name) == sha
        pins[str(directory / name)] = sha
sourcespath = base / 'radiance-canonical-source-repair-20261122/source-before/archive-map.json'
sources = load(sourcespath)
pins[str(sourcespath)] = digest(sourcespath)
for entry in sources.values():
    assert digest(entry['archive']) == entry['sha256']
    assert digest(entry['original_path']) == digest(entry['replacement']) == entry['replacement_sha256']
    for name in ['archive', 'original_path', 'replacement']:
        pins[entry[name]] = digest(entry[name])
mod = re.compile(r'^  (?:module|extmodule)\s+([^\s:]+)\s*:')
mapping = {}
with (new / 'FireSim.fir').open() as stream:
    for line in stream:
        m = mod.match(line)
        if m and m[1].startswith('TensorDotProductUnitFP16_4'):
            assert re.fullmatch(r'TensorDotProductUnitFP16_4(?:_\d+)?', m[1])
            mapping[m[1]] = m[1].replace('TensorDotProductUnitFP16_4', 'TensorDotProductUnit', 1)
assert mapping and len(mapping) == len(set(mapping.values()))
names = '|'.join(re.escape(n) for n in sorted(mapping, key=len, reverse=True))
token = re.compile(r'(?P<string>"(?:\\.|[^"\\])*")|(?P<location> @\[[^\]]*\])|(?P<name>(?<![A-Za-z0-9_$])(?:' + names + r')(?![A-Za-z0-9_$]))')


def normalize(line):
    return token.sub(lambda m: m[0] if m.lastgroup == 'string' else '' if m.lastgroup == 'location' else mapping[m[0]], line)


assert normalize('printf(clock, en, "literal @[keep] TensorDotProductUnitFP16_4") @[File.scala 1:2]\n') == 'printf(clock, en, "literal @[keep] TensorDotProductUnitFP16_4")\n'
scala = sources['generators/radiance/src/main/scala/radiance/core/TensorDPU.scala']
before, after = [Path(scala[k]).read_text().splitlines() for k in ['archive', 'replacement']]
assert before[203] == after[207] and 'assert(inputs.valid === inC.valid,' in before[203]
old_location = 'TensorDPU.scala:204 assert(inputs.valid === inC.valid,'
new_location = 'TensorDPU.scala:208 assert(inputs.valid === inC.valid,'
diagnostics = collections.Counter()


# Observed exact old trace lane -> current canonical trace lane. The
# original strict comparison is retained as failed, not reclassified.
trace_permutation = {0: 5, 1: 7, 2: 0, 3: 8, 4: 4, 5: 3, 6: 2, 7: 6, 8: 1}
assert set(trace_permutation) == set(trace_permutation.values()) == set(range(9))
trace_counts = collections.Counter()
wrapper_lines = {'original': {}, 'current': {}}
payload = re.compile(r'^    connect tio\.traces\.`(\d+)`\.trace, traceNodesIn(_\d+)?\n$')
bore = re.compile(r'^    connect tio_traces_(\d+)_(clock|reset)_bore, tile_prci_domain(_\d+)?\.(clock|reset)\n$')

def trace_line(line, module, epoch, count=True):
    match = payload.fullmatch(line) if module == 'DigitalTop' else bore.fullmatch(line) if module == 'RadianceCluster' else None
    if not match:
        return line
    lane = int(match[1])
    assert lane in trace_permutation
    if module == 'DigitalTop':
        suffix, kind = match[2], 'payload'
    else:
        assert match[2] == match[4]
        suffix, kind = match[3], match[2]
    source_lane = 0 if suffix is None else int(suffix[1:])
    assert source_lane == (trace_permutation[lane] if epoch == 'original' else lane), (line, epoch)
    if count:
        trace_counts[epoch, kind, lane] += 1
    if epoch == 'current':
        return line
    canonical_suffix = '' if lane == 0 else '_' + str(lane)
    if module == 'DigitalTop':
        return f'    connect tio.traces.`{lane}`.trace, traceNodesIn{canonical_suffix}\n'
    return f'    connect tio_traces_{lane}_{kind}_bore, tile_prci_domain{canonical_suffix}.{kind}\n'


def modules(path, epoch):
    result, name, h, size = {}, None, None, 0
    raw = hashlib.sha256()
    with path.open(newline='') as stream:
        for line in stream:
            raw.update(line.encode())
            line = normalize(line)
            m = mod.match(line)
            if m:
                if name is not None:
                    result[name] = dict(sha256=h.hexdigest(), bytes=size)
                name = m[1]
                assert name not in result
                h, size = hashlib.sha256(), 0
            if name is not None:
                location = new_location if epoch == 'current' else old_location
                if location in line:
                    assert re.fullmatch(r'DotProductPipe(?:_\d+)?', name)
                    assert 'printf(clock, UInt<1>(0h1), ' in line
                    assert 'Assertion failed: adder inputs valid and C pipe valid went out-of-sync' in line
                    assert line.count(location) == 1
                    diagnostics[epoch] += 1
                    if epoch == 'current':
                        line = line.replace(new_location, old_location)
                if name in ['DigitalTop', 'RadianceCluster']:
                    wrapper_lines[epoch].setdefault(name, []).append(line)
                line = trace_line(line, name, epoch)
                b = line.encode()
                h.update(b)
                size += len(b)
    assert name is not None
    result[name] = dict(sha256=h.hexdigest(), bytes=size)
    assert raw.hexdigest() == pins[str(path)]
    return result


record.update(status='running_complete_original_FP16_hardware_comparison', input_sha256=pins,
              private_helper_renames=mapping)
save()
a, b = modules(old / 'FireSim.fir', 'original'), modules(new / 'FireSim.fir', 'current')
differences = dict(missing=sorted(set(a) - set(b)), added=sorted(set(b) - set(a)),
                   changed=sorted(n for n in set(a) & set(b) if a[n] != b[n]))
record['module_differences'] = differences
save()
assert not any(differences.values()), differences
assert diagnostics['original'] == diagnostics['current'] > 0
assert trace_counts == collections.Counter({(epoch, kind, lane): 1 for epoch in ['original', 'current'] for kind in ['payload', 'clock', 'reset'] for lane in range(9)})
# Real wrapper negative controls: wrong reset identity, duplicate payload
# source, and a changed compute-side line all must be rejected.
controls = []
for label, module, before, after in [
    ('wrong_trace_reset', 'RadianceCluster', 'connect tio_traces_0_reset_bore, tile_prci_domain_5.reset', 'connect tio_traces_0_reset_bore, tile_prci_domain_7.reset'),
    ('duplicate_trace_payload', 'DigitalTop', 'connect tio.traces.`0`.trace, traceNodesIn_5', 'connect tio.traces.`0`.trace, traceNodesIn_7'),
    ('changed_wrapper_hardware', 'DigitalTop', 'connect tio.traces.`0`.trace, traceNodesIn_5', 'connect tio.traces.`0`.trace, notTheOriginalPayload')]:
    original_lines = wrapper_lines['original'][module]
    assert sum(before in line for line in original_lines) == 1
    mutant = [line.replace(before, after) for line in original_lines]
    try:
        normalized = [trace_line(line, module, 'original', False) for line in mutant]
        assert normalized == wrapper_lines['current'][module]
    except AssertionError:
        controls.append(dict(name=label, rejected=True))
    else:
        raise AssertionError(label + ' was accepted')
record['trace_observer_enumeration'] = dict(original_lane_to_current_lane=trace_permutation, all_nine_payload_clock_reset_routes_verified=True, changed_payload_routes=8, changed_clock_routes=8, changed_reset_routes=8, original_compute_and_memory_preserved=True, numeric_trace_stream_order_preserved=False, negative_controls=controls)
annotations = load(old / 'FireSim.anno.json')
actual = load(new / 'FireSim.anno.json')
substitutions = collections.Counter()
for item in annotations:
    if item.get('class') == 'firrtl.options.TargetDirAnnotation' and item.get('directory') == str(old.resolve()):
        item['directory'] = str(new.resolve())
        substitutions['TargetDirAnnotation'] += 1
    if item.get('class') == 'firrtl.transforms.BlackBoxInlineAnno' and item.get('name') in ['VX_tensor_dpu.sv', 'VX_dp_ram.sv']:
        entry = next(e for n, e in sources.items() if Path(n).name == item['name'])
        assert item['text'] == Path(entry['archive']).read_text()
        item['text'] = Path(entry['replacement']).read_text()
        substitutions[item['name']] += 1
assert substitutions['VX_tensor_dpu.sv'] > 0 and substitutions['VX_dp_ram.sv'] > 0
canonical = lambda values: collections.Counter(json.dumps(x, sort_keys=True, separators=(',', ':')) for x in values)
# The same private DPU ABI alpha-renames used for every hardware body must
# also cover its annotation references and dedup group. Never alter inline
# SV text or arbitrary annotation strings using a global replacement.
renamed_annotations = collections.Counter()
for item in actual:
    if item.get('class') not in ['firrtl.transforms.DontTouchAnnotation', 'firrtl.transforms.DedupGroupAnnotation']:
        continue
    target = item.get('target', '')
    names = [name for name in mapping if target == '~FireSim|' + name or target.startswith('~FireSim|' + name + '>')]
    if not names:
        continue
    assert len(names) == 1
    name = names[0]
    item['target'] = '~FireSim|' + mapping[name] + target[len('~FireSim|' + name):]
    if item['class'] == 'firrtl.transforms.DedupGroupAnnotation':
        assert set(item) == {'class', 'target', 'group'} and item['group'] == 'TensorDotProductUnitFP16_4'
        item['group'] = mapping['TensorDotProductUnitFP16_4']
    else:
        assert set(item) == {'class', 'target'}
    renamed_annotations[item['class']] += 1
assert renamed_annotations == {'firrtl.transforms.DontTouchAnnotation': 104, 'firrtl.transforms.DedupGroupAnnotation': 8}
assert canonical(annotations) == canonical(actual), 'Unexpected annotation difference'
record['private_DPU_annotation_renames'] = dict(renamed_annotations)
assert all(digest(p) == h for p, h in pins.items())
record.update(status='passed_complete_original_FP16_compute_memory_and_annotations_with_explicit_trace_enumeration_change',
              module_definitions=len(a), annotation_objects=len(actual), original_module_hashes=a,
              exact_assertion_source_pointer_changes=dict(diagnostics), explicit_annotation_substitutions=dict(substitutions))
save()
print(record['status'], len(a), 'complete hardware definitions', len(actual), 'annotations', flush=True)
