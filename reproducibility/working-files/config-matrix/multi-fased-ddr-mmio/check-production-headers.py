from pathlib import Path
import datetime
import hashlib
import json
import re
import subprocess
import sys
import time

root = Path.cwd()
base = root / '.local/config-matrix'
work = base / 'multi-fased-ddr-mmio'
tests = root / 'sims/firesim/sim/goldengate-circt/test/Support'
sys.path.insert(0, str(tests))
from MultiFASEDHeaderTest import check_header

def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def load(path): return json.loads(Path(path).read_text())
def fragments(path):
    return re.findall(r'#ifdef GET_BRIDGE_CONSTRUCTOR\s*\nregistry.add_widget\(new FASEDMemoryTimingModel\(.*?#endif // GET_BRIDGE_CONSTRUCTOR', Path(path).read_text(), re.S)

native = load(work / 'header-test.json')
compiler = load(work / 'compiler.json')
assert sha(native['path']) == native['sha256']
assert sha(compiler['path']) == compiler['sha256']
pending = {p.parent.name for p in (base / 'multi-fased-ddr/validated/progress').glob('*/result.json')}
assert len(pending) == 10
rows = []
while pending:
    for name in sorted(list(pending)):
        receipt = work / 'validated/progress' / name / 'result.json'
        if not receipt.exists(): continue
        result = load(receipt)
        assert result['returncode'] == 0, (name, result['stderr_tail'])
        assert result['compiler_sha256'] == compiler['sha256']
        directory = receipt.parent / 'candidate'
        for path, digest in result['products'].items(): assert sha(directory / path) == digest
        snapshot = directory / 'post-fame-fpga-top.mlir'
        assert sha(snapshot) == result['debug_snapshots'][snapshot.name]
        source = Path(result['source_receipt']).parent / 'FireSim.anno.json'
        header = directory / 'FireSim-generated.const.h'
        out = work / 'production-headers' / name
        out.mkdir(parents=True, exist_ok=True)
        memory = result['settings']['memory']
        dram = memory.startswith(('FCFS', 'FRFCFS'))
        schema = None
        if dram:
            bits = 36 if '64GB' in memory else 34 if '16GB' in memory else 33
            kind = ('frfcfs' if memory.startswith('FRFCFS') else 'fcfs') + ('-llc' if 'LLC' in memory else '')
            schema = base / f'ddr-organizations/source/programming-{bits}-{kind}/catalogue.json'
        abi = check_header(header, snapshot, source, out / 'abi', '/usr/bin/c++', schema)
        row = dict(name=name, dram=dram, models=abi['models'], receipt=str(receipt), receipt_sha256=sha(receipt),
            source_constructor_sha256=sha(source), abi_report_sha256=sha(out / 'abi/verification.json'),
            read_entries=abi['read_address_entries'], write_entries=abi['write_address_entries'])
        if dram:
            independent = out / 'fased.const.h'
            command = [native['path'], '--multi', str(snapshot), str(independent)]
            with (out / 'native.log').open('w') as log:
                process = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT)
            assert process.returncode == 0, (name, (out / 'native.log').read_text())
            assert '5 late-model atomic negatives' in (out / 'native.log').read_text()
            assert fragments(independent) == fragments(header), name
            row.update(late_atomic_rejections=5, repeat_rejection=True, command=command,
                header_tool_sha256=native['sha256'], independent_header_sha256=sha(independent), native_log_sha256=sha(out / 'native.log'))
        else:
            old = base / 'multi-fased-ddr/validated/progress' / name
            previous = load(old / 'result.json')
            assert previous['returncode'] == 0
            unchanged = [n for n, digest in result['products'].items() if previous['products'].get(n) == digest]
            for n in result['products']:
                if n not in unchanged:
                    assert n == 'firrtl_black_box_resource_files.f'
                    a = (old / 'candidate' / n).read_text(); b = (directory / n).read_text()
                    assert a.replace(str(old / 'candidate'), 'OUTPUT') == b.replace(str(directory), 'OUTPUT')
            row.update(unchanged_products=unchanged, path_only_resource_list=True)
        rows.append(row); pending.remove(name)
        (out / 'verification.json').write_text(json.dumps(row, indent=2) + '\n')
        print(name, 'passed', abi['models'], 'models', flush=True)
    if pending: time.sleep(5)

assert len(rows) == 10 and sum(r['models'] for r in rows if r['dram']) == 16
record = dict(passed=True, completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    compiler_sha256=compiler['sha256'], header_test_sha256=native['sha256'],
    complete_original_compiles=len(rows), complete_ddr_cases=sum(r['dram'] for r in rows),
    complete_ddr_models=sum(r['models'] for r in rows if r['dram']),
    compiled_ddr_read_entries=sum(r['read_entries'] for r in rows if r['dram']),
    compiled_ddr_write_entries=sum(r['write_entries'] for r in rows if r['dram']), rows=rows,
    scope='All original multiple-model compiler outputs, source-ordered generated driver constructors, original Scala register catalogue addresses and five full DDR header snapshots with late atomic rejection. Runtime behavior is validated separately at explicit component cuts; full matrix completion is not claimed.')
(work / 'production-verification.json').write_text(json.dumps(record, indent=2) + '\n')
