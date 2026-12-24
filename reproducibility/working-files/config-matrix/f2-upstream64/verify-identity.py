from pathlib import Path
import hashlib, json
root = Path.cwd(); work = root / '.local/config-matrix/f2-upstream64'
def load(p): return json.loads(Path(p).read_text())
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def compare(a, b, scope):
    da = load(a); db = load(b)
    assert da['products'].keys() == db['products'].keys(), (a, b)
    identical = 0; lists = 0
    for name, expected in da['products'].items():
        pa = a.parent / 'candidate' / name; pb = b.parent / 'candidate' / name
        assert sha(pa) == expected and sha(pb) == db['products'][name]
        if expected == db['products'][name]: identical += 1; continue
        assert name == 'firrtl_black_box_resource_files.f', (scope, name)
        ra = [Path(line) for line in pa.read_text().splitlines() if line.strip()]
        rb = [Path(line) for line in pb.read_text().splitlines() if line.strip()]
        assert [(p.name, sha(p)) for p in ra] == [(p.name, sha(p)) for p in rb]
        lists += 1
    return {'scope': scope, 'receipt': str(a), 'receipt_sha256': sha(a),
            'reference_receipt': str(b), 'reference_receipt_sha256': sha(b),
            'compiler_sha256': da['compiler_sha256'], 'reference_compiler_sha256': db['compiler_sha256'],
            'identical_products': identical, 'path_only_resource_manifests': lists}
historical = {}
for folder in ['nitefury-regressions', 'nitefury-final-regressions', 'nitefury-native-slices']:
    for receipt in (root / '.local/config-matrix' / folder / 'rows').glob('*/result.json'):
        d = load(receipt)
        if d['target'] == 'chipyard.RocketConfig' and not d['settings']['memory'] and d['status'] == 'compiled':
            historical[d['platform']] = receipt
regressions = []
for receipt in (root / '.local/config-matrix/f2-upstream64-regressions/rows').glob('*/result.json'):
    d = load(receipt); assert d['status'] == 'compiled'
    regressions.append(compare(receipt, historical[d['platform']], d['platform']))
assert len(regressions) == 8
named = {}
for receipt in (root / '.local/config-matrix/f2-upstream64-native/rows').glob('*/result.json'):
    d = load(receipt); assert d['status'] == 'compiled'
    named[d['target'], d['settings']['memory']] = receipt
aliases = []
for target in ['chipyard.EmptyChipTopConfig', 'chipyard.MMIOScratchpadOnlyRocketConfig', 'chipyard.MbusScratchpadOnlyRocketConfig']:
    for profile in ['LBP32R32W', 'FCFS16GBQuadRankLLC4MB', 'FRFCFS16GBQuadRankLLC4MB']:
        aliases.append(compare(named[target, profile], named[target, ''], target + ':' + profile))
aliases.append(compare(named['chipyard.RocketConfig', 'LBP32R32W'], named['chipyard.RocketConfig', ''], 'Rocket constructor caps LBP32'))
for target in ['chipyard.RocketConfig', 'chipyard.TraceGenConfig']:
    receipt = work / 'supplemental' / (target + '-DefaultF2Config') / 'result.json'
    aliases.append(compare(receipt, named[target, ''], target + ':Base/DefaultF2'))
for count in [1, 2]:
    a = work / 'supplemental' / f'nic{count}-DefaultF2Config' / 'result.json'
    b = work / 'supplemental' / f'nic{count}-BaseF2Config' / 'result.json'
    aliases.append(compare(a, b, f'nic{count}:Base/DefaultF2'))
assert len(aliases) == 14
out = {'passed': True, 'other_platform_regression_pairs': len(regressions), 'equivalent_setting_pairs': len(aliases),
       'other_platform_regressions': regressions, 'aliases': aliases,
       'identical_products': sum(x['identical_products'] for x in regressions + aliases),
       'path_only_resource_manifests': sum(x['path_only_resource_manifests'] for x in regressions + aliases)}
(work / 'identity-verification.json').write_text(json.dumps(out, indent=2) + '\n')
print(json.dumps({k:v for k,v in out.items() if k not in ['other_platform_regressions', 'aliases']}))
