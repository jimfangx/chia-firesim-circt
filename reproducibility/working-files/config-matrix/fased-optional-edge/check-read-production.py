from pathlib import Path
import hashlib, json, re

out = Path(__file__).resolve().parent
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def modules(path):
    return {m[1]: m[0] for m in re.finditer(r'^module\s+(\w+)\b[\s\S]*?^endmodule', path.read_text(), re.M)}
def normalized(text):
    # The API-level helper exporter retains anonymous fixture locations, while
    # production compilation strips debug locations. Remove only those trailing
    # source-location comments; retain every declaration/expression/attribute.
    return re.sub(r'[ \t]+// -:\d+:\d+$', '', text, flags=re.M)
cases = []
for case, whole, capacity in [('p16-b256-r16-d64', 'none-named', 16),
                              ('p32-b256-r32-d64', 'none32-named', 32),
                              ('p1-b256-r16-d64', 'some-flight-one', 1)]:
    paths = [out / 'read-rtl' / case / 'native.mlir.sv',
             out / ('native-' + whole + '-f2') / 'FireSim-generated.sv']
    isolated, production = [modules(p) for p in paths]
    roots = ['GGFASEDReadIDTranslation', f'GGFASEDReadBuffer{capacity}x256', 'GGFASEDReadScheduler']
    closure = set()
    def visit(name):
        assert name in isolated and name in production, name
        if name in closure: return
        closure.add(name)
        for instance in re.finditer(r'\b(\w+)\s+\w+\s*\(', isolated[name]):
            if instance[1] in isolated: visit(instance[1])
    for name in roots: visit(name)
    comparisons = {}
    for name in sorted(closure):
        a, b = isolated[name], production[name]
        assert normalized(a) == normalized(b), (case, name)
        comparisons[name] = 'identical' if a == b else 'source_location_comments_only'
    cases.append({'case': case, 'whole_compile': whole,
                  'rtl_sha256': {str(p): digest(p) for p in paths}, 'modules': comparisons})
record = {'status': 'passed', 'cases': cases,
          'scope': 'Production optional-edge read buffer, ID translator, scheduler and all their emitted RAM/dependency module bodies match the actual modules used in original/native stateful RTL comparison; only anonymous fixture source-location comments removed.'}
(out / 'read-production-identity.json').write_text(json.dumps(record, indent=2) + '\n')
print('Actual optional-edge production read helper identity passed', sum(len(c['modules']) for c in cases), 'module comparisons', flush=True)
