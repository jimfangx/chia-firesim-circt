from pathlib import Path
from fractions import Fraction
import hashlib, json, re

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
load = lambda p: json.loads(Path(p).read_text())
receipt = out / 'elaboration-results.json'
data = load(receipt)
assert data['all_invocations_finished'] and len(data['elaborations']) == 6
assert all(digest(p) == h for p, h in data['input_sha256'].items())
pins = {str(p): digest(p) for p in [receipt, Path(__file__)]}
results = []
for name in ['LargeSPIFlashROMRocketConfig', 'SmallSPIFlashRocketConfig', 'ManyPeripheralsRocketConfig']:
    original, adapted = [next(s for s in data['elaborations'] if s['target'] == 'chipyard.' + name and s['mode'] == mode)
                         for mode in ['original', 'firesim']]
    paths = [Path(s['output']) for s in [original, adapted]]
    proofpath = out / (name + '-digitaltop-comparison.json')
    proof = load(proofpath)
    assert proof['status'] == 'passed'
    assert all(digest(p) == h for p, h in proof['input_sha256'].items())
    pins[str(proofpath)] = digest(proofpath)
    annotations = [load(p / 'FireSim.anno.json') for p in paths]
    clocks = []
    for rows in annotations:
        keys = [a['widgetConstructorKey'] for a in rows if a.get('widgetClass') == 'midas.widgets.ClockBridgeModule']
        assert len(keys) == 1
        mapping = {}
        for clock in keys[0]['clocks']:
            for alias in clock['name'].split(','):
                mapping[alias] = str(Fraction(clock['multiplier'], clock['divisor']))
        clocks.append(mapping)
    assert all(clocks[1].get(alias) == ratio for alias, ratio in clocks[0].items())
    params = {}
    current = None
    for line in (paths[0] / 'FireSim.fir').read_text().splitlines():
        match = re.match(r'^  (?:module|extmodule)\s+(\S+)\s*:', line)
        if match:
            current = match[1]
        elif current and current.startswith('SimSPIFlashModel'):
            match = re.match(r'^    parameter (\w+) = (.+)', line)
            if match:
                params[match[1]] = json.loads(match[2])
    metadata = list(adapted['spi_metadata'].values())
    assert len(metadata) == 1
    meta = metadata[0]
    assert params['CAPACITY_BYTES'] == meta['capacity_bytes']
    assert bool(params['READONLY']) == meta['read_only'] and params['PLUSARG'] == meta['plusarg']
    # The original file-memory environment is outside the target. It must
    # move to the host, rather than remaining as unimplemented target DPI.
    assert not any('SimSPIFlashModel' in a.get('target', '') or a.get('name') == 'plusarg_file_mem.cc'
                   for a in annotations[1])
    for path in paths:
        for filename in ['FireSim.fir', 'FireSim.anno.json']:
            pins[str(path / filename)] = digest(path / filename)
    results.append({'target': 'chipyard.' + name,
                    'identical_original_DigitalTop_definitions': proof['identical_reachable_definitions'],
                    'comparison_sha256': digest(proofpath), 'original_flash_parameters': params,
                    'host_metadata': meta, 'clock_alias_ratios': clocks,
                    'all_original_target_clock_ratios_preserved': True})
record = {'status': 'passed', 'input_sha256': pins, 'targets': results,
          'scope': 'All original aligned DigitalTop definitions, clocks and original flash parameters match three digital-pad adapters. ChipTop pad wrapper is intentionally adapted. Source backend protocol, native compilation and runtime integration have separate proofs. Whole original-controller execution and normal build installation remain pending.',
          'full_matrix_complete': False}
(out / 'source-fidelity-verification-v2.json').write_text(json.dumps(record, indent=2) + '\n')
print('All three SPI DigitalTop, clock and source-parameter comparisons passed', flush=True)
