from pathlib import Path
import collections
import hashlib
import json
import time

root = Path.cwd(); work = root / '.local/config-matrix/multi-fased-ddr'
def load(p): return json.loads(Path(p).read_text())
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()
def ctors(rows):
    return collections.Counter(json.dumps((r['widgetClass'], r.get('widgetConstructorKey')), sort_keys=True)
        for r in rows if 'widgetClass' in r)
compiler = load(work / 'compiler.json'); assert sha(compiler['path']) == compiler['sha256']
rows = []; seen = set()
while len(seen) < 10:
    for receipt in sorted((work / 'validated/progress').glob('*/result.json')):
        if receipt in seen: continue
        d = load(receipt); assert d['compiler_sha256'] == compiler['sha256']
        source = Path(d['source_receipt']); assert sha(source) == d['source_receipt_sha256']
        reference = Path(d['reference_receipt']); assert sha(reference) == d['reference_receipt_sha256']
        before = load(reference); assert before['inputs'] == d['inputs']
        for n, h in d['inputs'].items(): assert sha(source.parent / n) == h
        original = load(source.parent / 'FireSim.anno.json')
        models = sum(r.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel' for r in original)
        candidate = receipt.parent / 'candidate'
        dram = d['settings']['memory'].startswith(('FCFS', 'FRFCFS'))
        row = dict(name=d['name'], dram=dram, models=models, receipt=str(receipt), receipt_sha256=sha(receipt))
        if dram:
            assert d['returncode'] == 1 and 'multiple FASED DDR MMIO attachments are unsupported' in d['stderr_tail'], (d['name'], d['stderr_tail'])
            stem = 'post-fame-fased-write-egress'
            assert sha(candidate / (stem + '.mlir')) == before['debug_snapshots'][stem + '.mlir']
            report = work / 'original-attachments' / d['name'] / 'verification.json'
            while not report.exists(): time.sleep(2)
            proof = load(report); assert proof['passed'] and proof['models'] == models
            row.update(endpoint='independent_ddr_mmio', original_attachment_report=str(report), original_attachment_report_sha256=sha(report),
                helper_body_replays=proof['helper_body_replays'], wrapper_leaf_routes=proof['wrapper_leaf_routes'])
        else:
            assert d['returncode'] == 0, (d['name'], d['stderr_tail'])
            stem = 'post-fame-fpga-top'
            assert sha(candidate / (stem + '.mlir')) == before['debug_snapshots'][stem + '.mlir']
            for n, h in d['products'].items(): assert sha(candidate / n) == h
            assert sha(candidate / 'FireSim-generated.const.h') == before['products']['FireSim-generated.const.h']
            row.update(endpoint='complete_compile', pre_header_ir_byte_identical=True, driver_header_byte_identical=True,
                previous_header_abi_report=str(root / '.local/config-matrix/multi-fased-headers/production-abi' / d['name'] / 'verification.json'))
            abi = load(row['previous_header_abi_report']); assert abi['passed'] and abi['models'] == models
            row['previous_header_abi_report_sha256'] = sha(row['previous_header_abi_report'])
        retained = load(candidate / (stem + '-all.json'))
        assert not (ctors(original) - ctors(retained)), 'source bridge/clock constructor lost'
        row['source_bridge_and_clock_constructors_preserved'] = True
        rows.append(row); seen.add(receipt); print(row, flush=True)
    if len(seen) < 10: time.sleep(2)
assert len(rows) == 10 and sum(r['models'] for r in rows) == 32
ddr = [r for r in rows if r['dram']]; latency = [r for r in rows if not r['dram']]
assert len(ddr) == len(latency) == 5 and sum(r['models'] for r in ddr) == sum(r['models'] for r in latency) == 16
record = dict(passed=True, compiler_sha256=compiler['sha256'], original_target_profile_probes=10,
    actual_models=32, original_ddr_timing_models=16, original_ddr_timing_cases=5,
    expected_multiple_ddr_mmio_rejections=5, complete_original_latency_compiles=5,
    unchanged_original_latency_hardware_and_headers=5, original_ddr_helper_body_replays=sum(r['helper_body_replays'] for r in ddr),
    original_ddr_wrapper_leaf_routes=sum(r['wrapper_leaf_routes'] for r in ddr),
    full_multiple_fased_supported=False, full_matrix_complete=False, rows=rows,
    scope='All original DDR cases advance through independent constructor-sized timing and reach the next explicit MMIO guard. Their unchanged write-egress IR is independently attached and checked with the same native library sources. Five original LatencyPipe cases still complete with byte-identical pre-header hardware and driver headers; the previous exact-header ABI executions are bound by hashes, not counted as new executions. No full multi-model DDR simulator is claimed.')
(work / 'production-verification.json').write_text(json.dumps(record, indent=2) + '\n')
