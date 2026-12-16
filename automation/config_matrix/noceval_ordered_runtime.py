#!/usr/bin/env python3
"""Build the NoCEval runtime with a verified original callback execution order.

Reuse the common runtime builder in a separate output/source epoch. The public
noceval_runtime.py CLI delegates here; historical unordered receipts retain
their original source epochs.
"""
import argparse
import json
from pathlib import Path
import shutil

from matrix import digest, write_json
import noceval_runtime as runtime
from noceval_ordered_backend import generate

ROOT = Path(__file__).resolve().parents[2]
ORDERED = ROOT / 'automation/config_matrix/reference/noceval_ordered'
OVERRIDES = ['source_noceval.h', 'noceval_host_runtime.h', 'firesim_top.cc']


def build(args):
    output = args.output.resolve()
    assert not output.exists()
    reference = output.parent / (output.name + '-ordered-reference')
    reference.mkdir(parents=True, exist_ok=False)
    target = json.loads((args.candidate.parent / 'result.json').read_text())['target'].rsplit('.', 1)[-1]
    pins = {str(p): digest(p) for p in [Path(__file__).resolve(),
                                       args.callback_order.resolve(),
                                       *[ORDERED / name for name in OVERRIDES]]}
    for p in runtime.REFERENCE.iterdir():
        if p.is_file():
            pins[str(p)] = digest(p)
            shutil.copy2(p, reference / p.name)
    for name in OVERRIDES:
        shutil.copy2(ORDERED / name, reference / name)
    write_json(reference / 'ordering-provenance.json', {
        'input_sha256': pins, 'target': target,
        'scope': 'Original backend with explicit reviewed source callback scheduling.'})
    original_reference, original_generate = runtime.REFERENCE, runtime.generate
    try:
        runtime.REFERENCE = reference
        runtime.generate = lambda meta, anno, out: generate(
            meta, anno, out, args.callback_order, target)
        runtime.build(args)
    finally:
        runtime.REFERENCE, runtime.generate = original_reference, original_generate
    assert all(digest(p) == h for p, h in pins.items())
    receipt = output / 'verification.json'
    result = json.loads(receipt.read_text())
    assert result['status'] == 'passed'
    write_json(output / 'ordering-verification.json', {
        'status': 'passed_ordered_runtime_build', 'input_sha256': pins,
        'runtime_receipt_sha256': digest(receipt), 'target': target,
        'callback_order': json.loads((output / 'backend/generation.json').read_text())['callback_order'],
        'scope': 'Build/link proof only; full native workload fidelity remains a separate proof.',
        'full_matrix_complete': False})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--elaboration', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--control-snapshot', type=Path)
    parser.add_argument('--callback-order', type=Path, required=True)
    parser.add_argument('--jobs', type=int, default=1)
    parser.add_argument('--build-f2-driver', action='store_true')
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    build(args)
