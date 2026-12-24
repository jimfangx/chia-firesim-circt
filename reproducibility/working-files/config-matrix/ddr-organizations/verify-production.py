from pathlib import Path
import collections, hashlib, json, re, subprocess, sys
root = Path.cwd(); work = root / '.local/config-matrix/ddr-organizations'
sys.path.insert(0, str(root / 'sims/firesim/sim/goldengate-circt/test/Transforms'))
from HostMemoryCrossbarRTLTest import module, ports
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()
def load(p): return json.loads(Path(p).read_text())
output = work / 'production-verification.json'
cache = {r['receipt']: r for r in load(output)['rows']} if output.exists() else {}
paths = list((root / '.local/config-matrix/ddr-organizations-native/rows').glob('*/result.json'))
paths += list((work / 'supplemental').glob('*/result.json'))
rows = []; rejections = []
compiler_sha = sha(root / '.local/goldengate-circt-tests/goldengate-circt')
platforms = {'u200': (34,16,16,512,25,1,True,False), 'u250': (34,16,16,512,25,1,True,False),
             'u280': (34,16,16,512,25,1,True,False), 'corigin': (33,16,16,512,25,1,True,False),
             'v80': (35,16,6,512,25,1,False,False), 'vcu118': (31,6,4,512,25,2,False,False),
             'f1': (34,16,16,512,25,4,False,True), 'f2': (36,16,16,512,32,1,False,True),
             'nitefury': (30,16,4,128,25,1,False,False)}
for receipt in sorted(paths):
    d = load(receipt); matrix = 'status' in d
    case = {} if matrix else d['case']
    source = Path(d['input_dir'] if matrix else case['source']); metadata = load(source / 'result.json')
    for name, expected in metadata['products'].items(): assert sha(source / name) == expected, name
    if matrix: assert d['inputs'] == metadata['products']
    else: assert sha(source / 'result.json') == d['source_receipt_sha256']
    assert d['compiler_sha256'] == compiler_sha
    annos = load(source / 'FireSim.anno.json')
    fased = [a['widgetConstructorKey'] for a in annos if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
    assert len(fased) == 1
    key = fased[0]; address = key['axi4Edge']['address']
    allocation = ((max(x['base'] | x['mask'] for x in address) - min(x['base'] for x in address) + 4096) // 4096) * 4096
    if (d['status'] != 'compiled' if matrix else d['returncode'] != 0):
        assert not matrix and case.get('expect_capacity_rejection') and allocation == 128 * (1 << 30)
        assert 'allocation exceeds physical host memory capacity' in d['stderr_tail']
        rejections.append({'receipt': str(receipt), 'sha256': sha(receipt), 'original_allocation': allocation,
                           'board_capacity': 1 << 36}); continue
    candidate = receipt.parent / 'candidate'
    for name, expected in d['products'].items(): assert sha(candidate / name) == expected, name
    if str(receipt) in cache:
        old = cache[str(receipt)]; assert old['receipt_sha256'] == sha(receipt)
        rows.append(old); continue
    platform = d['platform'] if matrix else case['platform']
    if matrix:
        fragment = d['settings']['memory']; size = 33 if '8GB' in fragment else 36 if '64GB' in fragment else 34
        profile = ('fcfs' if fragment.startswith('FCFS') else 'frfcfs') + ('-llc' if fragment.endswith('LLC4MB') else '')
    else: size = case['size_bits']; profile = case['profile']
    rowbits = size - 8; default_mask = (1 << (size - 18)) - 1
    sv_path = candidate / 'FireSim-generated.sv'; sv = sv_path.read_text(); clean = re.sub(r'//[^\n]*', '', sv)
    hdr = (candidate / 'FireSim-generated.const.h').read_text()
    extracted = load(candidate / 'post-bridge-extraction-all.json')
    constructors = lambda xs: collections.Counter(json.dumps((a['widgetClass'], a.get('widgetConstructorKey')), sort_keys=True)
                                                  for a in xs if 'widgetClass' in a)
    assert not (constructors(annos) - constructors(extracted)), 'original bridge or clock constructors changed'
    bank = ports(module(clean, 'GGFASEDBankStateTracker'))
    assert bank['cmdRow'] == ('input', rowbits) and bank['openRow'] == ('output', rowbits)
    mmio_body = module(clean, 'GGFASEDFRFCFSMMIO'); mmio = ports(mmio_body)
    assert mmio['rowAddrMask'] == ('output', rowbits)
    assert f"32'h{default_mask:X}".lower() in mmio_body.lower(), 'wrong source row-mask reset default'
    controller = re.search(r'^module (GGFASED(?:FCFS|FRFCFS)Controller\d+)\(', clean, re.M)[1]
    assert ports(module(clean, controller))['rowAddrMask'] == ('input', rowbits)
    assert ('GGFASEDFCFSController' in controller) == profile.startswith('fcfs')
    assert ('module GGFASEDLLCModel(' in sv) == profile.endswith('-llc')
    memory_bits, memory_ids, cpu_ids, cpu_bits, control_bits, channels, qsfp, pcim = platforms[platform]
    shim = module(clean, 'F1Shim'); fields = ports(shim)
    expected = {'io_master_aw_bits_addr': ('input', control_bits), 'io_master_aw_bits_id': ('input', 12),
                'io_pcis_aw_bits_addr': ('input', 64), 'io_pcis_aw_bits_id': ('input', cpu_ids),
                'io_pcis_w_bits_data': ('input', cpu_bits), 'io_pcis_r_bits_data': ('output', cpu_bits)}
    for i in range(channels):
        expected[f'io_slave_{i}_aw_bits_addr'] = ('output', memory_bits)
        expected[f'io_slave_{i}_aw_bits_id'] = ('output', memory_ids)
    for name, value in expected.items(): assert fields[name] == value, (platform, name, fields.get(name), value)
    assert any(n.startswith('io_qsfp') for n in fields) == qsfp
    assert any(n.startswith('io_pcim') for n in fields) == pcim
    if pcim:
        for name in ['aw_valid', 'w_valid', 'ar_valid', 'r_ready', 'b_ready']:
            assert f"assign io_pcim_{name} = 1'h0;" in shim
    assert f'.ctrl = AXI4Config{{12, {control_bits}, 32}}' in hdr
    assert f'.mem = AXI4Config{{{memory_ids}, {memory_bits}, 64}}' in hdr
    assert f'.mem_num_channels = {channels},' in hdr
    assert (f'.cpu_managed = AXI4Config{{{cpu_ids}, 64, {cpu_bits}}}' in hdr) == ('module GGCPUStreamRead(' in sv)
    assert '.fpga_managed = std::nullopt' in hdr
    origins = load(candidate / 'FireSim-generated.memory-origins.json'); binding = origins['binding']
    with sv_path.open('rb') as f: assert hashlib.sha256(f.read(binding['bytes'])).hexdigest() == binding['sha256']
    assert len(origins['memories']) == 1
    edge = key['axi4Edge']; widths = key['axi4Widths']; capacity = min(16 if profile.startswith('fcfs') else 32, edge['maxFlight'])
    virtual = edge['idReuse'] * 16 * edge['maxReadTransfer'] * widths['dataBits']
    physical = capacity * edge['maxReadTransfer'] * widths['dataBits']
    translated = virtual > 0x20000 and virtual > physical + 0x10000
    entries = 1 << ((edge['maxReadTransfer'] * (1 if translated else edge['idReuse']) - 1).bit_length())
    memory = origins['memories'][0]['source']
    assert memory['depth'] == (capacity if translated else 16) * entries and memory['width'] == widths['dataBits'] + 1
    arbiter = module(clean, 'GGLoadMemRequestArbiter')
    # Aggregate ports can be narrower than a board's physical multi-channel span.
    aggregate_bits = ports(arbiter)['out_bits_len'][1]
    assert f"assign out_bits_len = in_0_valid ? in_0_bits_len : {aggregate_bits}'h{allocation // 8:X};".lower() in arbiter.lower()
    if case.get('kind') == 'capacity': assert allocation == case['capacity_gib'] * (1 << 30)
    if case.get('kind') == 'nic':
        assert hdr.count('new simplenic_t(') == 2 and allocation == (1 << 28)
    if case.get('kind') == 'features':
        assert '[CIRCT_FEATURE]' in hdr and 'new synthesized_assertions_t' in hdr and allocation == (1 << 28)
        assert ('new autocounter_t' in hdr) if case['counter'] == 'WithAutoCounter' else ('[AutoCounter] feature_domain0_' in hdr)
    command = ['c++', '-std=c++20', '-fsyntax-only'] + ['-I' + str(root / n) for n in
        ['sims/firesim/sim/midas/src/main/cc', 'generators/firechip/bridgestubs/src/main/cc',
         '.conda-env/riscv-tools/include', '.conda-env/include']]
    command += ['-I' + str(candidate), str(root / '.local/config-matrix/lbp32/header-probe.cc')]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
    assert result.returncode == 0, result.stdout
    rows.append({'receipt': str(receipt), 'receipt_sha256': sha(receipt), 'compiler_sha256': compiler_sha,
                 'platform': platform, 'profile': profile, 'dram_size_bits': size, 'row_bits': rowbits,
                 'guest_allocation': allocation, 'source_receipt': str(source / 'result.json'),
                 'source_receipt_sha256': sha(source / 'result.json'), 'kind': 'named' if matrix else case['kind'],
                 'actual_row_state_and_programming_widths_verified': True, 'source_row_mask_default_verified': True,
                 'original_constructor_and_clock_metadata_preserved': True, 'physical_platform_geometry_preserved': True,
                 'memory_origin_bound_to_final_sv': True, 'actual_cpp_header_valid': True, 'header_command': command})
    print(receipt.parent.name, platform, profile, size, 'verified', flush=True)
record = {'passed': True, 'compiler_sha256': compiler_sha, 'verified_rows': len(rows), 'rows': rows,
          'expected_capacity_rejections': rejections, 'full_matrix_complete': False,
          'selected_runs_complete': len(rows) == 130 and len(rejections) == 2}
output.write_text(json.dumps(record, indent=2) + '\n')
print('verified', len(rows), 'capacity rejections', len(rejections))
