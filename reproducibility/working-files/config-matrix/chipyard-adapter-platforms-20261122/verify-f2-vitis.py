from pathlib import Path
import hashlib, json, re

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
summary = json.loads((out / 'summary-f2-vitis.json').read_text())
sdk = json.loads((out / 'sdk-f2-vitis.json').read_text())
assert summary['counts'] == {'compiled': 8} and summary['selection_complete']
assert sdk['verified_rows'] == 8 and sdk['selection_complete']
rows = [(p, json.loads(p.read_text())) for p in out.glob('rows/*/result.json')]
rows = [(p, j) for p, j in rows if j['platform'] in ['f2', 'vitis']]
assert len(rows) == 8
uart, inputs = [], {}
for path, row in rows:
    assert row['status'] == 'compiled'
    runtime_path = out / 'sdk' / row['row_id'] / 'result.json'
    runtime = json.loads(runtime_path.read_text())
    assert runtime['returncode'] == 0
    assert all(digest(p) == h for p, h in runtime['input_sha256'].items())
    inputs[str(path)] = digest(path)
    inputs[str(runtime_path)] = digest(runtime_path)
    if row['target'] != 'chipyard.UARTTSIRocketConfig':
        continue
    candidate = path.parent / 'candidate'
    annotation_file = candidate / ('post-fame-vitis-platform-all.json' if row['platform'] == 'vitis'
                                   else 'post-fame-uart-control-all.json')
    annotations = json.loads(annotation_file.read_text())
    bridges = [a for a in annotations if a.get('widgetClass') == 'firechip.goldengateimplementations.UARTBridgeModule']
    assert len(bridges) == 2
    assert [a['widgetConstructorKey']['div'] for a in bridges] == [17, 8680]
    assert [a['clockInfo']['divisor'] for a in bridges] == [500, 1]
    header_file = candidate / 'FireSim-generated.const.h'
    header = header_file.read_text()
    indices = re.findall(r'registry.add_widget\(new uart_t\(.*?\},\s*(\d+),\s*args\s*\)\);', header, re.S)
    assert indices == ['0', '1']
    inputs.update({str(p): digest(p) for p in [annotation_file, header_file]})
    uart.append({'platform': row['platform'], 'console_divisor': 17, 'raw_uart_tsi_divisor': 8680,
                 'console_clock_divisor': 500, 'raw_uart_clock_divisor': 1,
                 'runtime_uart_indices': [0, 1], 'raw_endpoint_is_second_uart': True})
fidelity = root / '.local/config-matrix/chipyard-adapter-fidelity-v3-20261122/verification.json'
proof = json.loads(fidelity.read_text())
assert proof['status'] == 'passed'
record = {'status': 'passed', 'compiler_sha256': summary['compiler_sha256'],
          'frontend_sha256': sdk['frontend_epochs'][0], 'verified_compile_and_sdk_cells': 8,
          'targets': summary['targets'], 'platforms': ['f2', 'vitis'],
          'source_fidelity': {p['family']: p['identical_target_and_cell_definitions'] for p in proof['families']},
          'actual_uart_sampling_and_indices': uart, 'input_sha256': inputs,
          'evidence_sha256': {str(p): digest(p) for p in [out / 'summary-f2-vitis.json',
                                out / 'sdk-f2-vitis.json', fidelity, Path(__file__)]},
          'scope': 'Four original source-preserving standalone targets, full native compile+SDK on F2 and Vitis. Actual two-UART clock/divisor metadata and driver indices retained. Full ten-platform40cell selection still running; remaining platform guards and option crossbars are not counted here.',
          'full_matrix_complete': False}
(out / 'verification-f2-vitis.json').write_text(json.dumps(record, indent=2) + '\n')
print('Eight source-preserving F2/Vitis native+SDK cells verified, including raw UART sampling and indices', flush=True)
