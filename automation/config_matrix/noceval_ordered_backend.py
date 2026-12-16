#!/usr/bin/env python3
"""Preserve a transparently observed original NoCEval DPI callback schedule.

The original C++ model shares mutable state between endpoints. HDL scheduling
of simultaneous DPI calls is unspecified; preserving names alone does not
preserve their execution order after moving BlackBoxes to another top module.
Each original BlackBox receives one host-side positive edge, in the verified
original order, before the single native target edge. Requests remain frozen.
"""
import json
from pathlib import Path
import shutil

from matrix import digest, write_json
from noceval_backend import generate as generate_unordered


def generate(metadata, annotations, output, callback_receipt, target):
    callback_receipt = Path(callback_receipt).resolve()
    oracle = json.loads(callback_receipt.read_text())
    assert oracle['status'] == 'passed_original_callback_order_all9'
    assert oracle['all_invocations_finished']
    assert all(digest(p) == h for p, h in oracle['input_sha256'].items())
    matches = [c for c in oracle['cases'] if c['target'] == target]
    assert len(matches) == 1 and matches[0]['all_full_original_output_identical']
    order = matches[0]['order']
    result = generate_unordered(metadata, annotations, output)
    output = Path(output).resolve()
    # Retain the complete predecessor generation as an immutable source epoch.
    predecessor = output / 'unordered'
    predecessor.mkdir()
    for p in output.iterdir():
        if p.is_file():
            shutil.copy2(p, predecessor / p.name)
    endpoints = result['metadata']['endpoints']
    labels = {f'{e["kind"]}:{e["id"]}': e['index'] for e in endpoints}
    assert len(order) == len(endpoints) and set(order) == set(labels)
    assert len(order) == len(set(order))
    indices = [labels[label] for label in order]
    sv = (output / 'NoCEvalSourceTop.sv').read_text()
    assert sv.count('input clock') == 1
    # Retain the scalar, inactive startup-probe port used by the existing
    # builder. Only the endpoint event clocks drive original BlackBoxes.
    sv = sv.replace('input clock', f'input clock,\ninput [{len(endpoints)-1}:0] clocks')
    for e in endpoints:
        instance = e['kind'] + ('_' + str(e['id']) if e['id'] else '')
        needle = instance + '(.clock(clock)'
        assert sv.count(needle) == 1
        sv = sv.replace(needle, instance + f'(.clock(clocks[{e["index"]}])')
    assert '.clock(clock)' not in sv
    (output / 'NoCEvalSourceTop.sv').write_text(sv)
    header = output / 'noceval_access.h'
    helpers = '\nconstexpr unsigned noceval_callback_order[] = {' + ','.join(map(str, indices)) + '};\n'
    if len(endpoints) <= 64:
        helpers += 'inline void noceval_clock_low(VNoCEvalSourceTop &model){model.clocks=0;}\n'
        helpers += 'inline void noceval_clock_raise(VNoCEvalSourceTop &model,unsigned i){model.clocks |= uint64_t(1)<<i;}\n'
    else:
        words = (len(endpoints) + 31) // 32
        helpers += f'inline void noceval_clock_low(VNoCEvalSourceTop &model){{for(unsigned i=0;i<{words};++i)model.clocks[i]=0;}}\n'
        helpers += 'inline void noceval_clock_raise(VNoCEvalSourceTop &model,unsigned i){model.clocks[i/32] |= uint32_t(1)<<(i%32);}\n'
    header.write_text(header.read_text() + helpers)
    result['input_sha256'].update({str(Path(__file__).resolve()): digest(__file__),
                                   str(callback_receipt): digest(callback_receipt)})
    result.update(callback_order=order, callback_indices=indices,
                  original_callback_order_target=target,
                  scope='Literal unchanged original TrafficEval BlackBoxes, IDs and configs, '
                        'with independently observed original DPI execution order. Host clocks '
                        'are separate scheduling controls for one shared logical target edge; '
                        'requests stay frozen and each endpoint ticks exactly once. Native '
                        'hardware and response registers are unchanged. Full-network '
                        'equivalence still requires an actual native runtime proof.')
    result['products'] = {p.name: digest(p) for p in output.iterdir()
                          if p.is_file() and p.name != 'generation.json'}
    assert all(digest(p) == h for p, h in result['input_sha256'].items())
    write_json(output / 'generation.json', result)
    return result
