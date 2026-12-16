#!/usr/bin/env python3
"""Build and check the literal DebugROB source backend for a future host bridge.

The reviewed original RTL and C++ sources are compiled without edits. Tests
exercise reset/clock phases, retained state, FIFO ordering, all 512 writeback
bits, independent harts, and more queued traces than a bounded hardware ROB.
Fault controls omit the pop falling edge, truncate writeback data, or alias
harts that differ only in bit 31.

This is a host component check, not a FireSim adapter or a matrix compilation
pass. Existing eligibility receipts retain their direct-RTL-placement scope.
Run with --output PATH_TO_NEW_DIRECTORY; existing output is never overwritten.
"""
from pathlib import Path
import argparse
import json
import os
import subprocess

from eligibility import REVIEWED_SOURCES
from matrix import digest, write_json

ROOT = Path(__file__).resolve().parents[2]
REFERENCE = ROOT / 'automation/config_matrix/reference/debug_rob'


def build(args):
    for name, expected in REVIEWED_SOURCES.items():
        if digest(ROOT / name) != expected:
            raise ValueError('Reviewed DebugROB source changed: ' + name)
    out = args.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    tool = ROOT / '.conda-env/bin/verilator'
    vsrc = ROOT / 'generators/rocket-chip/src/main/resources/vsrc/debug_rob.v'
    csrc = ROOT / 'generators/rocket-chip/src/main/resources/csrc/debug_rob.cc'
    files = [Path(__file__), tool, REFERENCE / 'DebugROBHostTop.sv',
             REFERENCE / 'source_contract.cpp',
             ROOT / 'automation/config_matrix/eligibility.py',
             ROOT / 'automation/config_matrix/matrix.py'] + [ROOT / name for name in REVIEWED_SOURCES]
    pins = {str(p): digest(p) for p in files}
    record = {
        'status': 'running', 'input_sha256': pins, 'steps': [],
        'reviewed_source_sha256': REVIEWED_SOURCES,
        'verilator_version': subprocess.check_output([str(tool), '--version'], text=True).strip(),
        'scope': ('Unmodified original DebugROB RTL/DPI C++ host component. '
                  'Clock/reset phases, unbounded shared hart queues and full 512-bit '
                  'writeback are required by a future FireSim bridge. '
                  'No new target compilation, SDK, adapter or FPGA execution claim.'),
        'full_matrix_complete': False,
    }
    env = dict(os.environ)
    env['PATH'] = str(ROOT / '.conda-env/bin') + ':' + env.get('PATH', '')

    def save():
        if any(digest(p) != h for p, h in pins.items()):
            raise RuntimeError('DebugROB source input changed during verification')
        write_json(out / 'verification.json', record)

    def run(name, command):
        with (out / (name + '.log')).open('w') as log:
            result = subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        record['steps'].append({'name': name, 'command': command,
                                'returncode': result.returncode,
                                'log_sha256': digest(out / (name + '.log'))})
        save()
        return result.returncode

    save()
    obj = out / 'obj'
    cmd = [str(tool), '--cc', '--exe', '--build', '--assert', '--no-timing', '-Wno-fatal',
           '-j', str(args.jobs), '--top-module', 'DebugROBHostTop', '--Mdir', str(obj),
           '-CFLAGS', '-std=c++17 -O2', str(REFERENCE / 'DebugROBHostTop.sv'),
           str(vsrc), str(csrc), str(REFERENCE / 'source_contract.cpp')]
    if run('build', cmd):
        raise RuntimeError('Original DebugROB build failed; see ' + str(out / 'build.log'))
    binary = obj / 'VDebugROBHostTop'
    record['binary_sha256'] = digest(binary)
    for name, flags in [('original', []), ('missing-pop-negedge', ['+drop-falling']),
                        ('truncated-writeback', ['+truncate-wdata']),
                        ('high-hart-bit-alias', ['+mask-hart'])]:
        rc = run(name, [str(binary)] + flags)
        text = (out / (name + '.log')).read_text()
        if name == 'original':
            if rc:
                raise RuntimeError('Original DebugROB contract failed: ' + str(out / (name + '.log')))
            record['coverage'] = json.loads(next(s for s in text.splitlines() if s.startswith('{')))
            if record['coverage']['queued_without_pop'] != 1024 or record['coverage']['writeback_bits'] != 512:
                raise RuntimeError('Incomplete DebugROB queue/data coverage')
        elif rc != 1 or 'original DebugROB trace differs from expected source contract' not in text:
            raise RuntimeError('DebugROB fault control did not detect ' + name)
    products = [obj / name for name in ['VDebugROBHostTop__ALL.a', 'debug_rob.o',
                                        'verilated.o', 'verilated_dpi.o', 'verilated_threads.o']]
    record['backend_products'] = {str(p): digest(p) for p in products}
    record.update(status='passed', all_invocations_finished=True)
    save()
    print(json.dumps({'output': str(out), 'status': 'passed', 'coverage': record['coverage'],
                      'firesim_adapter_complete': False}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=2)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    build(args)


if __name__ == '__main__':
    main()
