#!/usr/bin/env python3
"""Check and run the pinned batch with the existing compiler/audit ledger."""
import argparse
from collections import Counter
import fcntl
import importlib.util
from pathlib import Path
import re
import sys

from generate import BOARDS, HOST_GIB, LAST, LEVELS, OUT, capacity, command, identity, platform_flags, lines, profile, read
import matrix

# Reuse the previous resume, deadline, candidate retention and audit logic.
sys.path.append(str(LAST))
spec = importlib.util.spec_from_file_location('previous_runner', LAST/'run_batch.py')
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)
runner.BATCH = OUT
runner.RUN = OUT/'run'
audit_outputs = runner.audit_case


def audit_case(row, candidate):
    evidence = audit_outputs(row, candidate)
    if row['case']['platform'] == 'vitis':
        rtl = (candidate/'FireSim-generated.sv').read_text()
        shim = re.search(r'^module VitisShim\(.*?^endmodule\b', rtl, re.M | re.S)
        runner.require(shim and re.search(r'^\s+FPGATop\s+\w+\s*\(', shim[0], re.M),
                       'VitisShim does not instantiate the generated FPGATop')
        evidence['vitis_shim'] = True
        if '--control-address-bits=13' in row['platform_flags']:
            for port in ('awaddr','araddr'):
                runner.require(re.search(r'\[12:0\]\s+s_axi_lite_'+port+r'\b',shim[0]), 'Wrong AXI-Lite address width')
            tcl=(candidate/'FireSim-generated.ctrl_cdc.ipgen.tcl').read_text()
            runner.require('CONFIG.ADDR_WIDTH {13}' in tcl, 'Wrong control CDC width')
            evidence['control_address_bits']=13
    if '--host-memory-id-reuse=2,7' in row['platform_flags']:
        from HostMemoryCrossbarRTLTest import module, ports
        rtl = re.sub(r'//[^\n]*', '', (candidate/'FireSim-generated.sv').read_text())
        try:
            helper=ports(module(rtl,'GGHostXbarIDReuse'))
            top=ports(module(rtl,re.findall(r'^module (\w+)',rtl,re.M)[-1]))
        except RuntimeError as exc:
            raise ValueError(str(exc)) from exc
        annos=read(Path(row['prerequisite_evidence']['cache_directory'])/'FireSim.anno.json')
        total=1+sum(1<<a['widgetConstructorKey']['axi4Widths']['idBits'] for a in annos
                    if a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel')
        width=(total-1).bit_length()
        for ch in ('aw','ar','b','r'):
            runner.require(helper[f'source_{ch}_bits_id'][1]==width and helper[f'sink_{ch}_bits_id'][1]==2
                           and all(top[f'io_slave_{i}_{ch}_bits_id'][1]==6 for i in range(2)),
                           f'Wrong VCU118 {ch} ID width')
        evidence['host_id_widths']=[width,2,6]
    return evidence


runner.audit_case = audit_case


def preflight():
    summary = read(OUT/'summary.json')
    manifest = OUT/'cases.jsonl'
    compiler = Path(summary['compiler'])
    runner.require(matrix.digest(manifest) == summary['manifest_sha256'], 'Manifest pin mismatch')
    runner.require(matrix.digest(compiler) == summary['compiler_sha256'], 'Compiler pin mismatch')
    rows = list(lines(manifest))
    runner.require(len(rows) == summary['case_count'], 'Manifest row count differs')
    audit = read(OUT/'dedup-audit.json')
    runner.require(audit['manifest_sha256'] == summary['manifest_sha256'] and audit['row_count'] == len(rows),
                   'History audit does not cover this manifest')
    runner.require(audit['duplicate_rows'] == audit['pending_plan_overlaps'] == 0 and
                   not audit['parse_errors'] and not audit['unparsed_platform_profiles'],
                   'History audit found repeated recipes or unreadable evidence')
    runner.require(len({identity(r['case']) for r in rows}) == len(rows), 'Duplicate compiler recipe')
    runner.require(sum(r['estimate_seconds'] for r in rows) == summary['estimated_serial_seconds'],
                   'Estimated time differs from manifest')
    runner.require(Counter(r['case']['platform'] for r in rows) == summary['rows_by_platform'],
                   'Platform counts differ from manifest')
    pinned = {}
    for i, row in enumerate(rows):
        case, meta = row['case'], row['prerequisite_evidence']
        board, settings = case['platform'], case['settings']
        runner.require(board in BOARDS and board in summary['platforms'], f'Unknown platform in row {i}')
        runner.require(settings.keys() == LEVELS.keys() and all(v in LEVELS[a] for a,v in settings.items()),
                       f'Unknown FireSim setting in row {i}')
        runner.require(row['next_batch_index'] == i, f'Out of order case {i}')
        runner.require(row['compiler_sha256'] == summary['compiler_sha256'], f'Compiler pin changed in row {i}')
        runner.require(row['effective_profile'] == profile(board, settings), f'Profile differs in row {i}')
        runner.require(row['argv'] == command(compiler, i, meta, case), f'Command differs in row {i}')
        runner.require(row['platform_flags']==platform_flags(case['target'],board), 'Incorrect explicit platform parameters')
        ref=rows[row['group_start']]
        runner.require(ref['case']['target']==case['target'] and ref['case']['settings']==settings
                       and all(ref['prerequisite_evidence']['input_sha256'][k]==meta['input_sha256'][k]
                               for k in ('FireSim.fir','FireSim.anno.json')),f'Input or options differ in group {i}')
        inputs = OUT/'run/inputs'/meta['input_key']
        runner.require(Path(meta['cache_directory']) == inputs, f'Unexpected input directory in row {i}')
        # Identical Vitis and non-Vitis receipts may share the pinned files.
        # Verify the external blackbox hashes at each original source as well.
        source = Path(meta['cache_source'])
        binding = (inputs, source)
        if binding not in pinned:
            pins = {**meta['input_sha256'], 'result.json': meta['input_receipt_sha256']}
            for name, expected in pins.items():
                runner.require(matrix.digest(inputs/name) == expected, f'Input pin mismatch: {inputs/name}')
                if name.startswith('blackboxes/'):
                    # FIRRTL embeds the original absolute source snapshot.
                    runner.require(matrix.digest(source/name) == expected, f'External input pin mismatch: {source/name}')
            receipt = read(inputs/'result.json')
            runner.require(receipt['status'] == 'elaborated' and receipt['products'] == meta['input_sha256'],
                           f'Elaboration receipt mismatch: {inputs}')
            annotations = read(inputs/'FireSim.anno.json')
            actual_bytes, regions = capacity(annotations)
            pinned[binding] = meta, receipt['target'], actual_bytes, regions
        original_meta, target, actual_bytes, regions = pinned[binding]
        runner.require((meta, case['target']) == (original_meta, target), f'Inconsistent input binding in row {i}')
        runner.require(row['audit']['fased_models'] == len(regions) and row['audit']['fased_regions'] == regions,
                       f'FASED expectations differ from input in row {i}')
        host_bytes = HOST_GIB[board] << 30
        runner.require(actual_bytes <= host_bytes and row['physical_memory_check'] == {
            'allocated_bytes': actual_bytes, 'max_physical_bytes': host_bytes},
            f'Host memory evidence differs from input in row {i}')
    return summary, rows, len(pinned)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Verify inputs and manifest without compiling')
    args = parser.parse_args()
    summary, rows, input_count = preflight()
    if args.check:
        print(f'Validated {len(rows)} unique commands across {len(summary["platforms"])} platforms and {input_count} pinned inputs.')
        return
    with (runner.RUN/'runner.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        runner.run(summary, rows)


if __name__ == '__main__':
    main()
