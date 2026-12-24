from pathlib import Path
import argparse, hashlib, json, re, sys
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix


def module(sv, name):
    found = re.search(r'^module ' + re.escape(name) + r'\b(.*?)^endmodule', sv, re.M | re.S)
    assert found, name
    return found.group(0)


def ports(body):
    header = body[:body.index(');')]
    result = {}
    for found in re.finditer(r'\b(input|output|inout)\s+(?:\[(\d+):0\]\s*)?(.*?)(?=\b(?:input|output|inout)\b|$)', header, re.S):
        width = int(found[2]) + 1 if found[2] else 1
        for name in found[3].split(','):
            name = name.strip()
            if name:
                assert re.fullmatch(r'\w+', name), name
                result[name] = (found[1], width)
    return result


def check(receipt):
    row = json.loads(receipt.read_text())
    assert row['status'] == 'compiled', str(receipt)
    products, error = matrix.complete_files(receipt.parent / 'candidate', row['platform'])
    assert not error and products == row['products'], (receipt, error)
    for name, sha in row['inputs'].items():
        assert matrix.digest(Path(row['input_dir']) / name) == sha
    annos = json.loads((Path(row['input_dir']) / 'FireSim.anno.json').read_text())
    constructors = [a['widgetConstructorKey'] for a in annos
                    if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
    assert len(constructors) == 1
    ctor = constructors[0]
    guest_bits = ctor['axi4Widths']['addrBits']
    addresses = ctor['axi4Edge']['address']
    low = min(a['base'] for a in addresses)
    high = max(a['base'] | a['mask'] for a in addresses)
    allocated = ((high - low + 1 + 4095) // 4096) * 4096
    host_bits = {'corigin':33,'v80':35}.get(row['platform'],34)
    cpu_bits = 6 if row['platform']=='v80' else 16
    assert allocated <= (1 << host_bits)
    candidate = receipt.parent / 'candidate'
    sv = (candidate / 'FireSim-generated.sv').read_text()
    top = ports(module(sv, 'F1Shim'))
    for ch in ['aw', 'ar']:
        assert top[f'io_slave_0_{ch}_bits_addr'] == ('output', host_bits)
        assert top[f'io_slave_0_{ch}_bits_id'] == ('output', 16)
        assert top[f'io_pcis_{ch}_bits_addr'] == ('input', 64)
        assert top[f'io_pcis_{ch}_bits_id'] == ('input', cpu_bits)
        assert top[f'io_master_{ch}_bits_addr'] == ('input', 32 if row['platform'] == 'f2' else 25)
        assert top[f'io_master_{ch}_bits_id'] == ('input', 12)
    assert top['io_slave_0_w_bits_data'] == ('output', 64)
    assert top['io_slave_0_r_bits_data'] == ('input', 64)
    assert top['io_pcis_w_bits_data'] == ('input', 512)
    assert top['io_pcis_r_bits_data'] == ('output', 512)
    for i in range(2):
        for ch, direction in [('tx', 'output'), ('rx', 'input')]:
            name = f'io_qsfp_{ch}_{i}_bits'
            if row['platform'] in ['f2','v80']:
                assert name not in top
            else:
                assert top[name] == (direction, 256)
    writer = ports(module(sv, 'GGLoadMemWriter'))
    for name in ['req_bits_addr', 'req_bits_len', 'mem_aw_bits_addr']:
        assert writer[name][1] == host_bits
    translator = ports(module(sv, 'GGFASEDAddressTranslation'))
    for ch in ['aw', 'ar']:
        assert translator[f'in_{ch}_bits_addr'][1] == guest_bits
        assert translator[f'out_{ch}_bits_addr'][1] == host_bits
    arbiter = module(sv, 'GGLoadMemRequestArbiter')
    assert f"assign out_bits_len = in_0_valid ? in_0_bits_len : {host_bits}'h{allocated // 8:X};".lower() in arbiter.lower()
    for helper, register in [('GGLoadMemWriteMMIOBank', 'W_ADDRESS_H'), ('GGLoadMemReadRequests', 'R_ADDRESS_H')]:
        body = module(sv, helper)
        match = re.search(r'\breg\s+(?:\[(\d+):0\]\s*)?' + register + r'\s*;', body)
        assert match and (int(match[1]) + 1 if match[1] else 1) == host_bits - 32
    read = ports(module(sv, 'GGLoadMemReadRequests'))
    assert read['mem_ar_bits_addr'][1] == host_bits
    if row['platform'] in ['corigin','v80']:
        xdc = (candidate / 'FireSim-generated.implementation.xdc').read_text()
        assert 'firesim_top/' in xdc
        assert 'design_1_i' not in xdc and 'WRAPPER/CL' not in xdc
    if row['platform']=='v80':
        for ch,direction in [('aw','input'),('ar','input'),('w','input'),('b','output'),('r','output')]:
            assert top[f'io_pcis_{ch}_bits_id']==(direction,6)
        h=(candidate/'FireSim-generated.const.h').read_text()
        vh=(candidate/'FireSim-generated.const.vh').read_text()
        assert '.mem = AXI4Config{16, 35, 64}' in h and '.qsfp = FPGATopQSFPConfig{256, 0}' in h
        assert '`define MEM_ADDR_BITS 35\n' in vh and 'QSFP_HAS_CHANNEL' not in vh
        if re.search(r'^module GGCPUStreamRead\b',sv,re.M):
            assert '.cpu_managed = AXI4Config{6, 64, 512}' in h
            assert '`define CPU_MANAGED_AXI4_ID_BITS 6\n' in vh
        else:
            assert '.cpu_managed = std::nullopt' in h
        for name in ['GGCPUStreamRead','GGCPUStreamWrite','GGEmptyCPUStreamWrite',
                     'GGCPUStreamAWQueue2','GGCPUStreamRQueue2','GGCPUStreamBQueue2']:
            if not re.search(r'^module '+name+r'\b',sv,re.M):continue
            for port,(_,width) in ports(module(sv,name)).items():
                if port.endswith('_bits_id'):assert width==6,(name,port,width)
    return {'receipt': str(receipt), 'target': row['target'], 'platform': row['platform'],
            'profile': row['profile'], 'host_address_bits': host_bits,
            'guest_address_bits': guest_bits, 'cpu_id_bits':cpu_bits, 'allocated_bytes': allocated,
            'zero_fill_beats': allocated // 8, 'production_products': len(products)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('output', type=Path)
    parser.add_argument('--baseline-only', action='store_true')
    args = parser.parse_args()
    compiler = ROOT / '.local/goldengate-circt-tests/goldengate-circt'
    sha = matrix.digest(compiler)
    receipts = [p for p in (ROOT / '.local/config-matrix/v80-native/rows').glob('*/result.json')
                if json.loads(p.read_text())['compiler_sha256'] == sha]
    if args.baseline_only:
        receipts = [p for p in receipts if all(not value for key, value in json.loads(p.read_text())['settings'].items() if key not in ['memory', 'nic_mode'])]
    results = [check(p) for p in sorted(receipts)]
    result = {'compiler_sha256': sha, 'checked_rows': len(results), 'rows': results}
    out = args.output
    matrix.write_json(out, result)
    print(json.dumps({'compiler_sha256': sha, 'checked_rows': len(results)}))
