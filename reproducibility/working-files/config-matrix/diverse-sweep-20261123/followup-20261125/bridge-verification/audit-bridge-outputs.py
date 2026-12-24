"""Check the native F2 bridge products before retiring generated artifacts."""
import hashlib
import json
from pathlib import Path
import re
import sys

work = Path(__file__).resolve().parent
root = work.parents[4]
sys.path.insert(0, str(root / 'automation/config_matrix'))
from matrix import complete_files


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


reports = []
for name in sys.argv[1:]:
    run = work / name
    run_result = json.loads((run / 'result.json').read_text())
    assert run_result['returncode'] == 0
    candidate = run / 'candidate'
    product_hashes, error = complete_files(candidate, 'f2')
    assert not error, error
    if run_result.get('products'):
        assert run_result['products'] == product_hashes
    rtl = (candidate / 'FireSim-generated.sv').read_text()
    header = (candidate / 'FireSim-generated.const.h').read_text()
    evidence = {
        'index': run_result['index'],
        'compiler_sha256': run_result['compiler_sha256'],
        'seconds': run_result['seconds'],
        'products': product_hashes,
        'receipt': str(run / 'result.json'),
        'receipt_sha256': sha(run / 'result.json'),
    }
    if run_result['index'] == 110:
        for symbol in ('GGCTCEncoder', 'GGCTCDecoder', 'GGCTCTokenQueue10', 'GGCTCCPUStreamQueue3072', 'GGCTCMMIOBank'):
            assert re.search(rf'^module {symbol}\(', rtl, re.M), symbol
        for mode in ('to', 'from'):
            assert header.count(f'CTCBRIDGEMODULE_0_{mode}_cpu_stream') == 1
        ctc = re.search(r'new ctc_t\(simif, \*registry.get_stream_engine\(\), CTCBRIDGEMODULE_struct\{\.done = (\d+)\}, 0, args, (\d+), 3072, (\d+), 3072\)', header)
        assert ctc, 'Missing CTC driver constructor'
        evidence['ctc'] = {'done_address': int(ctc[1]), 'source_index': int(ctc[2]),
                           'sink_index': int(ctc[3]), 'queue_depth_each_direction': 3072}
    else:
        devices = {}
        for ctor in re.finditer(r'new blockdev_t\(\s+simif,\s*BLOCKDEVBRIDGEMODULE_struct\{(.*?)\},\s*(\d+),', header, re.S):
            register_map = {k: int(v) for k, v in re.findall(r'\.(\w+) = (\d+)', ctor[1])}
            index = int(ctor[2])
            assert index not in devices and len(register_map) == 26
            assert list(register_map.values()) == list(range(min(register_map.values()), max(register_map.values())+4, 4))
            devices[index] = register_map
        n = 4 if run_result['index'] == 114 else 1
        assert sorted(devices) == list(range(n)), devices.keys()
        assert len({v for r in devices.values() for v in r.values()}) == n*26
        for i in devices:
            bank = 'GGBlockDevMMIOBank' + (f'_{i}' if i else '')
            stage = 'GGBlockDevTokenEngine' + (f'_device{i}' if i+1 < n else '')
            assert re.search(rf'^module {bank}\(', rtl, re.M), bank
            assert re.search(rf'^\s+{stage}\s+BlockDevBridgeModule_{i}\s*\(', rtl, re.M), stage
        evidence['block_devices'] = devices
    reports.append(evidence)
    print(name, 'PASS', flush=True)

audit = work / 'bridge-output-audit.json'
audit.write_text(json.dumps(reports, indent=2)+'\n')
