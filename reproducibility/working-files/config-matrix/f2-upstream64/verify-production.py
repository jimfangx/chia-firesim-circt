from pathlib import Path
import collections, hashlib, json, re, subprocess, sys
root = Path.cwd(); work = root / '.local/config-matrix/f2-upstream64'
sys.path.insert(0, str(root / 'sims/firesim/sim/goldengate-circt/test/Transforms'))
from HostMemoryCrossbarRTLTest import module, ports
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''): h.update(block)
    return h.hexdigest()
def load(p): return json.loads(Path(p).read_text())
compiler_sha = sha(root / '.local/goldengate-circt-tests/goldengate-circt')
paths = list((root / '.local/config-matrix/f2-upstream64-native/rows').glob('*/result.json'))
paths += list((work / 'supplemental').glob('*/result.json'))
passed = []; rejected = []
for receipt in sorted(paths):
    d = load(receipt); matrix = 'status' in d
    source = Path(d['input_dir'] if matrix else d['case']['source'])
    metadata = load(source / 'result.json')
    assert d['compiler_sha256'] == compiler_sha
    for name, expected in metadata['products'].items(): assert sha(source / name) == expected, name
    if matrix: assert d['inputs'] == metadata['products']
    else: assert sha(source / 'result.json') == d['source_receipt_sha256']
    annos = load(source / 'FireSim.anno.json')
    fased = [a['widgetConstructorKey'] for a in annos if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
    span = 0
    if fased:
        assert len(fased) == 1
        a = fased[0]['axi4Edge']['address']
        span = ((max(x['base'] | x['mask'] for x in a) - min(x['base'] for x in a) + 4096) // 4096) * 4096
    if (d['status'] != 'compiled' if matrix else d['returncode'] != 0):
        assert not matrix and d['case'].get('expect_capacity_rejection') and span == 128 * (1 << 30)
        assert 'allocation exceeds physical host memory capacity' in d['stderr_tail']
        rejected.append({'receipt': str(receipt), 'sha256': sha(receipt), 'source_allocation': span,
                         'source_board_capacity': 1 << 36})
        continue
    candidate = receipt.parent / 'candidate'
    for name, expected in d['products'].items(): assert sha(candidate / name) == expected, name
    extracted = load(candidate / 'post-bridge-extraction-all.json')
    constructors = lambda xs: collections.Counter(json.dumps((a['widgetClass'], a.get('widgetConstructorKey')), sort_keys=True)
                                                  for a in xs if 'widgetClass' in a)
    assert not (constructors(annos) - constructors(extracted)), 'original bridge/clock constructors changed'
    sv = (candidate / 'FireSim-generated.sv').read_text()
    hdr = (candidate / 'FireSim-generated.const.h').read_text()
    shim = module(re.sub(r'//[^\n]*', '', sv), 'F1Shim')
    fields = ports(shim)
    expected = {'io_master_aw_bits_addr': ('input', 32), 'io_master_aw_bits_id': ('input', 12),
                'io_pcis_aw_bits_addr': ('input', 64), 'io_pcis_aw_bits_id': ('input', 16),
                'io_pcis_w_bits_data': ('input', 512), 'io_pcis_w_bits_strb': ('input', 64),
                'io_slave_0_aw_bits_addr': ('output', 36), 'io_slave_0_ar_bits_addr': ('output', 36),
                'io_slave_0_aw_bits_id': ('output', 16), 'io_slave_0_w_bits_data': ('output', 64),
                'io_pcim_aw_bits_addr': ('output', 64), 'io_pcim_aw_bits_id': ('output', 6),
                'io_pcim_w_bits_data': ('output', 512)}
    for name, value in expected.items(): assert fields[name] == value, (name, fields.get(name))
    assert not any(n.startswith('io_qsfp') for n in fields)
    for name in ['aw_valid', 'w_valid', 'ar_valid', 'r_ready', 'b_ready']:
        assert f"assign io_pcim_{name} = 1'h0;" in shim
    assert '.ctrl = AXI4Config{12, 32, 32}' in hdr and '.mem = AXI4Config{16, 36, 64}' in hdr
    assert ('.cpu_managed = AXI4Config{16, 64, 512}' in hdr) == ('module GGCPUStreamRead(' in sv)
    # Physical PCIM exists, but these CPU-managed recipes expose no active FPGA-managed endpoint.
    assert '.fpga_managed = std::nullopt' in hdr
    origins = load(candidate / 'FireSim-generated.memory-origins.json'); binding = origins['binding']
    with (candidate / 'FireSim-generated.sv').open('rb') as f: assert hashlib.sha256(f.read(binding['bytes'])).hexdigest() == binding['sha256']
    if fased:
        assert '.mem_num_channels = 1,' in hdr and span <= (1 << 36)
        assert 'WRAPPER/CL/firesim_top' in (candidate / 'FireSim-generated.implementation.xdc').read_text()
        arbiter = module(re.sub(r'//[^\n]*', '', sv), 'GGLoadMemRequestArbiter')
        expected_zero_fill = f"assign out_bits_len = in_0_valid ? in_0_bits_len : 36'h{span // 8:X};"
        assert expected_zero_fill.lower() in arbiter.lower(), 'wrong allocation-sized zero-fill beat count'
    else:
        assert not origins['memories'] and '.mem_num_channels = 0,' in hdr and 'new loadmem_t' not in hdr
    if not matrix:
        case = d['case']
        if case.get('capacity_gib'): assert span == case['capacity_gib'] * (1 << 30)
        if case.get('nic_count'):
            assert sum('SimpleNICBridge' in a.get('widgetClass', '') for a in annos) == case['nic_count']
            assert hdr.count('new simplenic_t(') == case['nic_count']
            assert span == (1 << 28), 'NIC modifier changed original Rocket memory'
        if case.get('counter'):
            assert '[CIRCT_FEATURE]' in hdr and 'new synthesized_assertions_t' in hdr
            assert ('new autocounter_t' in hdr) if case['counter'] == 'WithAutoCounter' else ('[AutoCounter] feature_domain0_' in hdr)
    command = ['c++', '-std=c++20', '-fsyntax-only'] + ['-I' + str(root / name) for name in
        ['sims/firesim/sim/midas/src/main/cc', 'generators/firechip/bridgestubs/src/main/cc',
         '.conda-env/riscv-tools/include', '.conda-env/include']]
    command += ['-I' + str(candidate), str(root / '.local/config-matrix/lbp32/header-probe.cc')]
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=90)
    assert result.returncode == 0, result.stdout
    passed.append({'receipt': str(receipt), 'sha256': sha(receipt), 'compiler_sha256': compiler_sha,
                   'source_receipt': str(source / 'result.json'), 'source_receipt_sha256': sha(source / 'result.json'),
                   'original_constructor_and_clock_metadata_preserved': True, 'guest_allocation': span,
                   'physical_geometry_verified': True, 'memory_origins_bound_to_final_sv': True,
                   'cpp_header_checked': True, 'header_command': command})
    print(receipt.parent.name, 'verified', flush=True)
record = {'passed': True, 'compiler_sha256': compiler_sha, 'verified_rows': len(passed),
          'expected_capacity_rejections': rejected, 'rows': passed, 'full_matrix_complete': False}
(work / 'production-verification.json').write_text(json.dumps(record, indent=2) + '\n')
print('verified', len(passed), 'capacity rejections', len(rejected))
