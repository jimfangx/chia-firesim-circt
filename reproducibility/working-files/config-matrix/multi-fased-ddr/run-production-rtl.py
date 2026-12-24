from pathlib import Path
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess

root = Path.cwd(); work = root / '.local/config-matrix/multi-fased-ddr'
spec = importlib.util.spec_from_file_location('ddr_source', work / 'run-source-rtl.py')
bench = importlib.util.module_from_spec(spec); spec.loader.exec_module(bench)
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
native = json.loads((work / 'native-test.json').read_text())
assert sha(native['path']) == native['sha256']
first = json.loads((work / 'production-rtl/count4-frfcfs-36/emission.json').read_text())
emitter = Path(first['command'][0]); assert sha(emitter) == first['emitter_sha256']
references = json.loads((work / 'reference-generations.json').read_text())
environment = dict(os.environ); environment['PATH'] = str(root / '.conda-env/bin') + ':' + environment.get('PATH', '')
rows = []
for ref in references:
    count, profile, bits = ref['count'], ref['profile'], ref['size_bits']
    name = f'count{count}-{profile}-{bits}'; out = work / 'production-rtl' / name
    out.mkdir(parents=True, exist_ok=True); commands = []
    def run(command, label):
        command = list(map(str, command)); commands.append(command)
        with (out / (label + '.log')).open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, env=environment)
    fixture = out / 'native.mlir'; sv = out / 'native.sv'; tb = out / 'tb.sv'
    previous_fixture = work / 'source-rtl' / name / 'native.mlir'
    previous_emission = out / 'emission.json'
    if previous_emission.exists():
        record = json.loads(previous_emission.read_text())
        assert record['returncode'] == 0 and record['emitter_sha256'] == sha(emitter)
        original_fixture = Path(record['command'][1]); assert sha(original_fixture) == record['input_sha256']
        shutil.copy2(original_fixture, fixture)
        assert sha(sv) == record['rtl_sha256']
        commands.append(record['command'])
    else:
        if previous_fixture.exists(): shutil.copy2(previous_fixture, fixture)
        else: run([native['path'], '--export', fixture, count, profile, bits], 'fixture')
        run([emitter, fixture, sv], 'emission')
    source = Path(ref['command'][-4]) / 'MultiFASEDDDRReference.v'
    assert sha(source) == ref['products'][str(source)]
    body, checked = bench.testbench(source.read_text(), sv.read_text(), count, profile, bits)
    text = sv.read_text(); names = re.findall(r'^module (\w+)', text, re.M)
    text = re.sub(r'\b(' + '|'.join(map(re.escape, names)) + r')\b', lambda m: 'Native_' + m[0], text)
    sv.write_text(text); tb.write_text(body.replace('MultiFASEDDDRNative nativeDUT', 'Native_MultiFASEDDDRNative nativeDUT'))
    run([root / '.conda-env/bin/verilator', '--binary', '--timing', '--assert', '-Wno-fatal', '-j', '2',
         '--top-module', 'tb', '--Mdir', out / 'obj', source, sv, tb], 'build')
    run([out / 'obj/Vtb'], 'run')
    text = (out / 'run.log').read_text(); coverage = json.loads(re.search(r'^\{.*\}$', text, re.M)[0])
    record = dict(name=name, models=count, profile=profile, size_bits=bits,
        source_outputs_checked=checked, coverage=coverage, commands=commands,
        native_test_sha256=native['sha256'], emitter_sha256=sha(emitter),
        sha256={str(p): sha(p) for p in [source, fixture, sv, tb, out / 'emission.log', out / 'build.log', out / 'run.log']})
    (out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
    rows.append(record); print(name, coverage, flush=True)
assert len(rows) == 4
result = dict(passed=True, runs=rows, native_test_sha256=native['sha256'], emitter_sha256=sha(emitter),
    total_simulation_clocks=sum(r['coverage']['cycles'] for r in rows),
    scope='Production emitSimulatorRTL output compared to complete original Scala DDR timing/optional LLC/releaser at independent target-request, functional-egress and programming boundaries. Every source output is checked, with response metadata/data guarded by validity. Native extra internal observations have no source IO counterpart. Independent causal scoreboards validate requests, response IDs, write lengths and complete drain or model-reset cancellation. This does not validate full wrappers, MMIO or complete simulators; those are separate checks.')
(work / 'production-rtl/verification.json').write_text(json.dumps(result, indent=2) + '\n')
