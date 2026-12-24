from pathlib import Path
import hashlib, json

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
summary = json.loads((out / 'summary.json').read_text())
sdk = json.loads((out / 'sdk/verification.json').read_text())
assert summary['selection_complete'] and summary['counts'] == {'compiled': 9}
assert sdk['selection_complete'] and sdk['verified_rows'] == 9
proofs = []
for path in out.glob('rows/*/result.json'):
    row = json.loads(path.read_text())
    runtime_path = out / 'sdk' / row['row_id'] / 'result.json'
    runtime = json.loads(runtime_path.read_text())
    assert runtime['returncode'] == 0
    assert all(digest(p) == h for p, h in runtime['input_sha256'].items())
    bits = row['settings']['control_address_bits']
    expected = int(bits.split('=')[1]) if bits else 25
    parameters = {'host_id_reuse': {'idBits': 2, 'maxFlight': 7}}
    if bits:
        parameters['control_address_bits'] = expected
    assert row['platform'] == 'vcu118'
    assert row['compiler_parameter_values'] == parameters
    assert row['compiler_platform_config'] == 'BaseXilinxVCU118Config'
    candidate = path.parent / 'candidate'
    header = (candidate / 'FireSim-generated.const.h').read_text()
    assert '.ctrl = AXI4Config{12, ' + str(expected) + ', 32}' in header
    annotations = json.loads((Path(row['input_dir']) / 'FireSim.anno.json').read_text())
    keys = [a['widgetConstructorKey'] for a in annotations
            if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
    count = 5 if 'QuadChannelBenchmark' in row['target'] else 9
    assert len(keys) == count
    assert all(k['axi4Widths']['idBits'] == 4 for k in keys)
    proofs.append({'target': row['target'], 'control_address_bits': expected,
                   'original_fased_models': count, 'original_target_id_bits': 4,
                   'parameters': parameters, 'receipt_sha256': digest(path),
                   'sdk_receipt_sha256': digest(runtime_path)})
assert len(proofs) == 9
record = {'status': 'passed', 'compiler_sha256': summary['compiler_sha256'],
          'frontend_sha256': sdk['frontend_epochs'][0], 'verified_compile_and_sdk_cells': 9,
          'platform': 'vcu118', 'host_id_reuse': {'idBits': 2, 'maxFlight': 7},
          'control_address_widths': [25, 13, 16], 'targets': summary['targets'], 'cells': proofs,
          'evidence_sha256': {str(p): digest(p) for p in [out / 'summary.json',
                                out / 'sdk/verification.json', out / 'terminal.json', Path(__file__)]},
          'scope': 'Three original multichannel library targets, each default/13/16 control widths and source-supported IDreuse2,7. All original5or9memory models and4-bit target IDs retained; actual companion records and native control schema agree. Source default physical-ID-span rejection is preserved. Structural compilation/SDK coverage; no additional9client RTL-equivalence claim. Full Chipyard matrix remains incomplete.',
          'full_matrix_complete': False}
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print('Nine multichannel parameter-composition cells compile+SDK verified', flush=True)
