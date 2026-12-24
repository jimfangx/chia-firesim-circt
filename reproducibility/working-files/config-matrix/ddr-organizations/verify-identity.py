from pathlib import Path
import hashlib, json, re, sys
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'ddr-organizations'
def load(p): return json.loads(p.read_text())
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()
sys.path.insert(0, str(root / 'sims/firesim/sim/goldengate-circt/test/Transforms'))
from HostMemoryCrossbarRTLTest import ports
def consumer_correction_only(a, b):
    # Normalize only the source-backed, deliberately unused FRFCFS output.
    # Every other module port, declaration and expression must match.
    def modules(path, current):
        text = re.sub(r'//[^\n]*', '', path.read_text())
        result = {}; corrections = []
        for m in re.finditer(r'^module (\w+)\b(.*?)^endmodule', text, re.M | re.S):
            name = m[1]; body = m[0]; end = body.index(');') + 2
            fields = ports(body); rest = body[end:]
            if current and name == 'GGFASEDFRFCFSMMIO':
                assert fields['transactionQueueDepth'] == ('output', 3)
                fields['transactionQueueDepth'] = ('output', 32)
                old = 'assign transactionQueueDepth = transactionQueueDepth_0[2:0];'
                assert rest.count(old) == 1
                rest = rest.replace(old, 'assign transactionQueueDepth = transactionQueueDepth_0;')
                corrections.append('three-bit source consumer')
            if current and 'registers_unused_transactionQueueDepth' in rest:
                # One declaration and one connection, with no logic consuming it.
                assert len(re.findall(r'\bregisters_unused_transactionQueueDepth\b', rest)) == 2
                assert len(re.findall(r'\.transactionQueueDepth\s*\(registers_unused_transactionQueueDepth\)', rest)) == 1
                old = 'wire [2:0]   registers_unused_transactionQueueDepth;'
                assert rest.count(old) == 1
                rest = rest.replace(old, 'wire [31:0]  registers_unused_transactionQueueDepth;')
                corrections.append('unused consumer wire')
            assert name not in result
            result[name] = (tuple(fields.items()), re.sub(r'\s+', '', rest))
        assert result
        return result, corrections
    current, corrections = modules(a, True); previous, _ = modules(b, False)
    assert current == previous, 'RTL changes exceed the unused source consumer correction'
    assert len(corrections) == 2
    return corrections
def compare(a, b, scope):
    da = load(a); db = load(b)
    assert da['products'].keys() == db['products'].keys(), (a, b)
    identical = 0; lists = 0; corrections = []; origin_rebindings = 0
    for name, expected in da['products'].items():
        pa = a.parent / 'candidate' / name; pb = b.parent / 'candidate' / name
        assert sha(pa) == expected and sha(pb) == db['products'][name]
        if expected == db['products'][name]: identical += 1; continue
        if name == 'FireSim-generated.sv':
            corrections = consumer_correction_only(pa, pb)
            continue
        if name == 'FireSim-generated.memory-origins.json':
            aa = load(pa); bb = load(pb)
            for obj, product in [(aa, pa.parent / 'FireSim-generated.sv'), (bb, pb.parent / 'FireSim-generated.sv')]:
                binding = obj.pop('binding')
                with product.open('rb') as f: assert hashlib.sha256(f.read(binding['bytes'])).hexdigest() == binding['sha256']
            assert aa == bb
            origin_rebindings += 1
            continue
        assert name == 'firrtl_black_box_resource_files.f', (scope, name)
        ra = [Path(line) for line in pa.read_text().splitlines() if line.strip()]
        rb = [Path(line) for line in pb.read_text().splitlines() if line.strip()]
        assert [(p.name, sha(p)) for p in ra] == [(p.name, sha(p)) for p in rb]
        lists += 1
    return {'scope': scope, 'receipt': str(a), 'receipt_sha256': sha(a),
            'reference_receipt': str(b), 'reference_receipt_sha256': sha(b),
            'compiler_sha256': da['compiler_sha256'], 'reference_compiler_sha256': db['compiler_sha256'],
            'identical_products': identical, 'path_only_resource_manifests': lists,
            'source_consumer_only_rtl_corrections': corrections, 'unchanged_memory_origins_rebound_to_sv': origin_rebindings}
references = []
for folder in ['f2-upstream64-native', 'f2-upstream64-regressions', 'nitefury-final-regressions',
               'nitefury-native-slices', 'lbp32-native', 'fcfs-llc-native', 'fcfs-llc-regressions']:
    for receipt in (base / folder / 'rows').glob('*/result.json'):
        d = load(receipt)
        if d.get('target') == 'chipyard.RocketConfig' and d.get('status') == 'compiled':
            # Older F2 observations use different physical memory geometry.
            if d['platform'] == 'f2' and folder != 'f2-upstream64-native': continue
            references.append((receipt, d))
regressions = []
for receipt in sorted((base / 'ddr-organizations-regressions/rows').glob('*/result.json')):
    d = load(receipt); assert d['status'] == 'compiled'
    matches = [(p, e) for p, e in references if all(e.get(k) == d.get(k) for k in
                ['target', 'platform', 'settings', 'inputs'])]
    if d['platform'] == 'corigin' and d['settings']['memory'] == 'FRFCFS16GBQuadRankLLC4MB':
        reference = work / 'identity-references/corigin-FRFCFS16GBQuadRankLLC4MB-before/result.json'
        assert load(reference)['inputs'] == d['inputs']
    else:
        assert matches, (d['platform'], d['settings'])
        reference = matches[0][0]
    regressions.append(compare(receipt, reference, d['platform'] + ':' + d['settings']['memory']))
assert len(regressions) == 16
named = {}
for receipt in (base / 'ddr-organizations-native/rows').glob('*/result.json'):
    d = load(receipt)
    if d['platform'] == 'f2' and d['status'] == 'compiled': named[d['target'], d['settings']['memory']] = receipt
aliases = []
for target in ['chipyard.RocketConfig', 'chipyard.TraceGenConfig']:
    for alias, fragment in [('DefaultF2FRFCFS16GBQuadRankConfig', 'FRFCFS16GBQuadRank'),
                            ('DefaultF2FRFCFS64GBQuadRankConfig', 'FRFCFS64GBQuadRank'),
                            ('DefaultF2LLCConfig', 'FRFCFS64GBQuadRankLLC4MB')]:
        receipt = work / 'supplemental' / (target + '-' + alias) / 'result.json'
        if '--partial' in sys.argv and ((not receipt.exists()) or
                ('16GB' not in fragment and (target, fragment) not in named)): continue
        reference = (work / 'identity-references' / (target + '-explicit-FRFCFS16GBQuadRank') / 'result.json'
                     if '16GB' in fragment else named[target, fragment])
        a = load(receipt); b = load(reference)
        original = load(Path(a['case']['source']) / 'result.json')['products']
        assert original == b['inputs']
        aliases.append(compare(receipt, reference, target + ':' + alias))
out = {'passed': True, 'other_platform_regression_pairs': len(regressions), 'equivalent_setting_pairs': len(aliases),
       'selected_identity_checks_complete': len(aliases) == 6,
       'other_platform_regressions': regressions, 'aliases': aliases,
       'identical_products': sum(x['identical_products'] for x in regressions + aliases),
       'path_only_resource_manifests': sum(x['path_only_resource_manifests'] for x in regressions + aliases)}
(work / 'identity-verification.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps({k:v for k,v in out.items() if k not in ['other_platform_regressions', 'aliases']}))
