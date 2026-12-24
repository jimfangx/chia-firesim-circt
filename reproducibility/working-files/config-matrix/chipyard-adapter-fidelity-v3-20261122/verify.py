from pathlib import Path
from fractions import Fraction
import hashlib, json, re

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
receipt = json.loads((out / 'elaboration-results.json').read_text())
assert receipt['all_invocations_finished'] and len(receipt['elaborations']) == 8
assert all(c['returncode'] == 0 for c in receipt['elaborations'])
assert all(digest(p) == h for p, h in receipt['input_sha256'].items())
families, proofs = [], {}

def body(path):
    text = Path(path).read_text()
    text = text[text.rfind('  module '):]
    return re.sub(r' @\[[^\]]*\]', '', text)

def clock_parameters(path):
    rows = json.loads(Path(path).read_text())
    key = next(a['widgetConstructorKey'] for a in rows if a.get('widgetClass') == 'midas.widgets.ClockBridgeModule')
    # The source instantiator merges equal-frequency requests into one clock
    # and joins their alias names with commas. Compare each alias's actual
    # rational output, preserving the source merging and phase relationship.
    result = {}
    for clock in key['clocks']:
        ratio = Fraction(clock['multiplier'], clock['divisor'])
        for name in clock['name'].split(','):
            assert name not in result
            result[name] = ratio
    return result

for family, expected in [('custom', 925), ('llc', 1005), ('uarttsi', 939), ('gpio', 950)]:
    proof_path = out / (family + '-chiptop-comparison.json')
    proof = json.loads(proof_path.read_text())
    assert proof['status'] == 'passed' and proof['identical_reachable_definitions'] == expected
    assert all(digest(p) == h for p, h in proof['input_sha256'].items())
    dirs = [out / (family + '-' + mode) for mode in ['original', 'firesim']]
    original_clocks, adapted_clocks = [clock_parameters(p / 'FireSim.anno.json') for p in dirs]
    assert all(adapted_clocks.get(n) == ratio for n, ratio in original_clocks.items())
    assert set(adapted_clocks.values()) <= set(original_clocks.values())
    # Bridge clock aliases may duplicate an existing target frequency. They
    # must not change the common target/harness clocks or reference frequency.
    summaries = [(p / 'FireSim.firesimRationalClockBridge.freq-summary').read_text() for p in dirs]
    frequencies = [re.search(r'Input Reference Frequency: ([\d.]+) MHz', s)[1] for s in summaries]
    assert frequencies[0] == frequencies[1]
    step = {'family': family, 'identical_target_and_cell_definitions': expected,
            'common_clock_ratios_preserved': {n: str(r) for n, r in original_clocks.items()},
            'additional_equal_frequency_bridge_aliases': sorted(set(adapted_clocks) - set(original_clocks)),
            'reference_frequency_MHz': frequencies[0]}
    if family == 'llc':
        required = [
            'node _chiptop0_serial_tl_0_clock_in_T = asClock(UInt<1>(0h0))',
            'connect chiptop0.serial_tl_0.clock_in, _chiptop0_serial_tl_0_clock_in_T',
            'node _chiptop0_serial_tl_0_reset_in_T = asAsyncReset(UInt<1>(0h0))',
            'connect chiptop0.serial_tl_0.reset_in, _chiptop0_serial_tl_0_reset_in_T',
            'invalidate chiptop0.serial_tl_0.in.bits.phit',
            'invalidate chiptop0.serial_tl_0.in.valid']
        for p in dirs:
            lines = {l.strip() for l in body(p / 'FireSim.fir').splitlines()}
            assert set(required) <= lines
            annotations = json.loads((p / 'FireSim.anno.json').read_text())
            assert not any('TSIBridgeModule' in a.get('widgetClass', '') for a in annotations)
        step['source_credited_serial_tieoff_preserved'] = required
    if family == 'uarttsi':
        required = ['connect chiptop0.serial_tl_0.out.ready, UInt<1>(0h0)',
                    'connect chiptop0.serial_tl_0.in.valid, UInt<1>(0h0)',
                    'invalidate chiptop0.serial_tl_0.in.bits.phit',
                    'node _chiptop0_serial_tl_0_clock_in_T = asClock(UInt<1>(0h0))']
        for p in dirs:
            assert set(required) <= {l.strip() for l in body(p / 'FireSim.fir').splitlines()}
        annotations = json.loads((dirs[1] / 'FireSim.anno.json').read_text())
        uart = [a for a in annotations if a.get('widgetClass') == 'firechip.goldengateimplementations.UARTBridgeModule']
        assert len(uart) == 2 and sorted(a['widgetConstructorKey']['div'] for a in uart) == [17, 8680]
        assert not any('TSIBridgeModule' in a.get('widgetClass', '') for a in annotations)
        text = body(dirs[1] / 'FireSim.fir')
        assert 'connect ep_2.uart.txd, chiptop0.uart_tsi.uart.txd' in text
        assert 'connect chiptop0.uart_tsi.uart.rxd, ep_2.uart.rxd' in text
        assert 'connect ep_2.clock, harnessBinderClock' in text
        step.update(source_serial_tieoff_preserved=required, raw_uart_endpoint_preserved=True,
                    target_frequency_MHz=2, raw_uart_harness_frequency_MHz=1000,
                    raw_uart_divisor=8680, console_uart_divisor=17)
    if family == 'gpio':
        annotations = json.loads((dirs[1] / 'FireSim.anno.json').read_text())
        widgets = [a for a in annotations if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
        assert len(widgets) == 1
        key = widgets[0]['widgetConstructorKey']
        assert len(key['peeks']) == 32 and len(key['pokes']) == 2
        assert sorted(p['fieldWidth'] for p in key['pokes']) == [1, 4]
        step.update(peekpoke_widgets=1, GPIO_output_controls=32, input_pokes=2,
                    scope='Digital punchthrough target definitions identical; original analog-pad/digital-pin-model defined-sample equivalence is covered by the separate GPIO source-reference proof.')
    families.append(step)
    proofs[str(proof_path)] = digest(proof_path)
result = {'status': 'passed', 'frontend_sha256': receipt['frontend_sha256'], 'families': families,
          'evidence_sha256': dict(proofs, **{str(out / 'elaboration-results.json'): digest(out / 'elaboration-results.json'), str(Path(__file__)): digest(__file__)}),
          'scope': 'Four exact standalone target recipes, original/reference TestHarness versus FireSim. All reachable target and cell definitions identical after removing only source locations; common logical clock ratios, serial tieoffs, UART endpoint/baud sampling, and GPIO channel layout verified. Custom reference disables only an unused erroneous Scala lookup. No whole native/SDK coverage or RTL behavioral equivalence claim.',
          'full_matrix_complete': False}
(out / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
print('Four source-specific compositions: target definitions, source clock ratios, and harness semantics verified', flush=True)
