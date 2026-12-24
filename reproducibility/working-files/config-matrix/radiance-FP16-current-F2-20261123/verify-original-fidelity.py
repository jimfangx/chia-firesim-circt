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
              scope='Complete original FP16 Radiance module/extmodule bodies and annotation multiset, allowing only explicit private precision/dimension ABI renames, quote-aware source-location metadata removal, exact unchanged TensorDPU assertion source-line pointer shift, target directory relocation and two previously independently validated resource substitutions. No operations, constants, types, state, clocks, ports or workload changes admitted. Native/SDK/resources/fullRTL/runtime/otherplatform/options and wholematrix remain separate.',
              full_matrix_complete=False)
proofpath = out / 'original-fidelity-verification.json'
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
pins = {str(p): digest(p) for p in [Path(__file__), old / 'result.json', new / 'result.json']}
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
assert canonical(annotations) == canonical(actual), 'Unexpected annotation difference'
assert all(digest(p) == h for p, h in pins.items())
record.update(status='passed_complete_original_FP16_Radiance_hardware_and_annotation_preservation',
              module_definitions=len(a), annotation_objects=len(actual), original_module_hashes=a,
              exact_assertion_source_pointer_changes=dict(diagnostics), explicit_annotation_substitutions=dict(substitutions))
save()
print(record['status'], len(a), 'complete hardware definitions', len(actual), 'annotations', flush=True)
