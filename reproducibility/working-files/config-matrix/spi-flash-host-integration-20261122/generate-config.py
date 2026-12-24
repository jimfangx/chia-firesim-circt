from pathlib import Path
import argparse, hashlib, json

p = argparse.ArgumentParser()
p.add_argument('--input', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
digest = lambda f: hashlib.sha256(Path(f).read_bytes()).hexdigest()
metadata_paths = sorted(a.input.glob('*.spiflash.json'))
assert len(metadata_paths) == 1, 'Current source backend requires one original spiflash0'
meta = json.loads(metadata_paths[0].read_text())
assert meta['schema'] == 1 and meta['request_width'] == 11 and meta['response_width'] == 4
assert meta['request_fields'] == {'sck': 0, 'cs': 1, 'reset': 2, 'data_lsb': 3, 'drive_lsb': 7}
assert meta['plusarg'] == 'spiflash0' and type(meta['read_only']) is bool
assert meta['capacity_bytes'] > 0 and not meta['capacity_bytes'] & (meta['capacity_bytes'] - 1)
assert meta['requires_source_backend'] and meta['requires_step_one_coordinator']
anno_path = a.input / 'FireSim.anno.json'
annotations = json.loads(anno_path.read_text())
pps = [x for x in annotations if x.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
assert len(pps) == 1
key = pps[0]['widgetConstructorKey']
assert {x['name']: x['fieldWidth'] for x in key['pokes']} == {'reset': 1, meta['response']: 4}
assert {x['name']: x['fieldWidth'] for x in key['peeks']} == {meta['request']: 11}
a.output.mkdir(parents=True, exist_ok=False)
header = '#pragma once\n#include "spi_flash_host_runtime.h"\n'
header += 'inline std::vector<spi_flash_host_config> spi_flash_host_configs() { return {{'
header += ','.join(json.dumps(meta[n]) for n in ['request', 'response', 'plusarg'])
header += ',' + str(meta['capacity_bytes']) + ',' + str(meta['read_only']).lower() + '}}; }\n'
(a.output / 'spi_flash_endpoints.h').write_text(header)
result = {'status': 'passed', 'metadata': meta,
          'input_sha256': {str(f.resolve()): digest(f) for f in metadata_paths + [anno_path, Path(__file__)]},
          'header_sha256': digest(a.output / 'spi_flash_endpoints.h'),
          'backend_compile_defines': ['SOURCE_FLASH_CAPACITY=' + str(meta['capacity_bytes']),
                                      'SOURCE_FLASH_READONLY=' + str(int(meta['read_only']))],
          'verilator_parameter_options': ['-GCAPACITY_BYTES=' + str(meta['capacity_bytes']),
                                         '-GREADONLY=' + str(int(meta['read_only']))],
          'full_matrix_complete': False}
(a.output / 'verification.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps({'generated': str(a.output), 'metadata': meta}))
