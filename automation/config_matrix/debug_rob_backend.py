#!/usr/bin/env python3
"""Generate a literal original-source DebugROB host model from bridge metadata.

This builds no FPGA and proves no runtime equivalence by itself. The generated
model retains one original RTL module per endpoint, with full-width ports and
the unchanged shared C++ queues. Native transport and callback-order proofs
must additionally cover the selected target's endpoint order and clocks.
"""
import argparse
import json
from pathlib import Path

from eligibility import REVIEWED_SOURCES
from matrix import digest, write_json

ROOT = Path(__file__).resolve().parents[2]
FIELDS = [('valid', 0, 0), ('iaddr', 1, 64), ('insn', 65, 128),
          ('priv', 129, 131), ('exception', 132, 132), ('interrupt', 133, 133),
          ('cause', 134, 197), ('tval', 198, 261), ('wdata', 262, 773)]
WIDTHS = {'push_trace': 874, 'push_wb': 611, 'pop_trace': 34}


def generate(metadata, annotations, output):
    metadata, annotations, output = map(lambda p: Path(p).resolve(), (metadata, annotations, output))
    output.mkdir(parents=True, exist_ok=False)
    pins = {str(p): digest(p) for p in [Path(__file__).resolve(), metadata, annotations]}
    for name, expected in REVIEWED_SOURCES.items():
        assert digest(ROOT / name) == expected, 'Reviewed source changed: ' + name
        pins[str(ROOT / name)] = expected
    meta = json.loads(metadata.read_text())
    assert meta['schema'] == 1 and meta['trace_width'] == 774
    assert meta['step_clock'] == 'fastest_reference'
    assert meta['requires_source_backend'] and meta['requires_step_one_coordinator']
    endpoints = meta['endpoints']
    assert 0 < len(endpoints) < 32 and [e['index'] for e in endpoints] == list(range(len(endpoints)))
    pps = [a['widgetConstructorKey'] for a in json.loads(annotations.read_text())
           if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
    assert len(pps) == 1
    peeks = {p['name']: p['fieldWidth'] for p in pps[0]['peeks']}
    pokes = {p['name']: p['fieldWidth'] for p in pps[0]['pokes']}
    assert pokes['reset'] == 1
    ports = [f'input [{len(endpoints)-1}:0] clocks']
    instances, setters, readers, config = [], [], [], []
    popmask, names = 0, set()
    for i, e in enumerate(endpoints):
        kind = e['kind']
        assert e['request_width'] == peeks[e['request']] == WIDTHS[kind]
        assert e['request'] not in names
        names.add(e['request'])
        width = WIDTHS[kind] - 1
        ports.append(f'input [{width-1}:0] request_{i}')
        connections = [f'.clock(clocks[{i}])', f'.reset(request_{i}[0])', f'.hartid(request_{i}[32:1])']
        if kind == 'push_trace':
            module = 'DebugROBPushTrace'
            connections += [f'.should_wb(request_{i}[33])', f'.has_wb(request_{i}[34])', f'.wb_tag(request_{i}[98:35])']
            connections += [f'.trace_{n}(request_{i}[{hi+99}:{lo+99}])' for n, lo, hi in FIELDS]
        elif kind == 'push_wb':
            module = 'DebugROBPushWb'
            connections += [f'.valid(request_{i}[33])', f'.wb_tag(request_{i}[97:34])', f'.wb_data(request_{i}[609:98])']
        else:
            module = 'DebugROBPopTrace'
            assert e['response_width'] == pokes[e['response']] == 774
            assert e['response'] not in names
            names.add(e['response'])
            ports.append(f'output [773:0] response_{i}')
            connections += [f'.trace_{n}(response_{i}[{hi}:{lo}])' for n, lo, hi in FIELDS]
            popmask |= 1 << i
        if kind != 'pop_trace':
            assert e['response'] is None and e['response_width'] == 0
        instances.append(module + f' endpoint_{i}(' + ','.join(connections) + ');')
        chunks = (width + 31) // 32
        if width <= 64:
            setters.append(f'case {i}: model.request_{i} = (uint64_t(words.at(0)) | (uint64_t(words.at(1)) << 32)) & ((uint64_t(1) << {width}) - 1); break;')
        else:
            setters.append(f'case {i}: for (unsigned j=0;j<{chunks};++j) model.request_{i}[j] = words.at(j); model.request_{i}[{chunks-1}] &= {(1 << (width % 32))-1}u; break;')
        if kind == 'pop_trace':
            readers.append(f'for (unsigned j=0;j<25;++j) result[{i}].push_back(model.response_{i}[j]);')
        config.append('{debug_rob_kind::' + kind + ',' + json.dumps(e['request']) + ',' + json.dumps(e['response'] or '') + '}')
    (output / 'DebugROBSourceTop.sv').write_text('module DebugROBSourceTop(\n' + ',\n'.join(ports) + '\n);\n' + '\n'.join(instances) + '\nendmodule\n')
    (output / 'debug_rob_access.h').write_text('''#pragma once
#include "VDebugROBSourceTop.h"
#include <vector>
#include <cstdint>
#include <stdexcept>
''' + f'constexpr unsigned debug_rob_endpoint_count={len(endpoints)}, debug_rob_pop_mask={popmask};\n' +
        'static void debug_rob_set_request(VDebugROBSourceTop &model,unsigned index,const std::vector<uint32_t> &words){switch(index){\n' +
        '\n'.join(setters) + '\ndefault:throw std::out_of_range("DebugROB endpoint index");}}\n' +
        'static std::vector<std::vector<uint32_t>> debug_rob_responses(VDebugROBSourceTop &model){\n' +
        f'std::vector<std::vector<uint32_t>> result({len(endpoints)});\n' + '\n'.join(readers) + '\nreturn result;}\n')
    (output / 'debug_rob_endpoints.h').write_text('#pragma once\n#include "debug_rob_cycle_coordinator.h"\n' +
        'inline std::vector<debug_rob_endpoint> debug_rob_host_endpoints(){return {' + ','.join(config) + '};}\n')
    assert all(digest(p) == h for p, h in pins.items())
    record = {'status': 'generated', 'input_sha256': pins, 'metadata': meta,
              'products': {p.name: digest(p) for p in output.iterdir() if p.is_file()},
              'scope': 'Generated original-source wrapper and port packing, in metadata order. '
                       'Original RTL/DPI queue source unchanged. Source ordering, native transport '
                       'and full runtime must be verified separately.', 'full_matrix_complete': False}
    write_json(output / 'generation.json', record)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--annotations', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    generate(args.metadata, args.annotations, args.output)
