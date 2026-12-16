#!/usr/bin/env python3
"""Generate a literal original TrafficEval RTL host model from checked metadata.

Original RTL, C++ traffic/metrics, VPI arguments and netrace remain source
dependencies. No traffic or threshold is replaced. The generated port packing
and original positive-edge/native-response phase need independent proofs.
"""
import argparse
import json
from pathlib import Path

from matrix import digest, write_json
from noceval_frontend import REVIEWED

ROOT = Path(__file__).resolve().parents[2]
WIDTHS = {'ingress': (66, 131), 'egress': (196, 3)}


def generate(metadata, annotations, output):
    metadata, annotations, output = (Path(p).resolve() for p in (metadata, annotations, output))
    output.mkdir(parents=True, exist_ok=False)
    files = [Path(__file__).resolve(), metadata, annotations]
    for name, expected in REVIEWED.items():
        assert digest(ROOT / name) == expected, 'Reviewed NoCEval source changed: ' + name
        files.append(ROOT / name)
    pins = {str(p): digest(p) for p in files}
    meta = json.loads(metadata.read_text())
    assert meta['schema'] == 1 and meta['step_clock'] == 'original_eval_clock_1to1'
    assert meta['requires_source_backend'] and meta['requires_step_one_coordinator']
    assert meta['callback_phase'] == 'before_target_posedge' and meta['native_response_registers']
    endpoints = meta['endpoints']
    assert endpoints and [e['index'] for e in endpoints] == list(range(len(endpoints)))
    assert len({e['config'] for e in endpoints}) == 1 and endpoints[0]['config']
    for kind in WIDTHS:
        assert [e['id'] for e in endpoints if e['kind'] == kind] == list(range(sum(e['kind'] == kind for e in endpoints)))
    assert {'ingress', 'egress'} == {e['kind'] for e in endpoints}
    assert [e['kind'] for e in endpoints] == sorted([e['kind'] for e in endpoints], reverse=True)
    pp = [a['widgetConstructorKey'] for a in json.loads(annotations.read_text())
          if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule']
    assert len(pp) == 1
    widths = {p['name']: p['fieldWidth'] for p in pp[0]['peeks'] + pp[0]['pokes']}
    ports, instances, setters, readers, configs = ['input clock'], [], [], [], []
    names = set()
    for i, e in enumerate(endpoints):
        kind, identity = e['kind'], e['id']
        assert type(identity) is int and identity >= 0
        request, response = WIDTHS[kind]
        assert e['request_width'] == widths[e['request']] == request
        assert e['response_width'] == widths[e['response']] == response
        assert e['request'] not in names and e['response'] not in names
        names.update([e['request'], e['response']])
        ports += [f'input [{request-1}:0] request_{i}', f'output [{response-1}:0] response_{i}']
        connections = ['.clock(clock)', f'.reset(request_{i}[0])', f'.current_cycle(request_{i}[64:1])']
        if kind == 'ingress':
            module = 'TrafficEvalIngress'
            connections += [f'.flit_out_ready(request_{i}[65])', f'.flit_out_valid(response_{i}[0])',
                            f'.flit_out_head(response_{i}[1])', f'.flit_out_tail(response_{i}[2])',
                            f'.flit_out_egress_id(response_{i}[66:3])', f'.flit_out_unique_id(response_{i}[130:67])']
        else:
            module = 'TrafficEvalEgress'
            connections += [f'.flit_in_valid(request_{i}[65])', f'.flit_in_head(request_{i}[66])',
                            f'.flit_in_tail(request_{i}[67])', f'.flit_in_ingress_id(request_{i}[131:68])',
                            f'.flit_in_unique_id(request_{i}[195:132])', f'.flit_in_ready(response_{i}[0])',
                            f'.success(response_{i}[1])', f'.fatal(response_{i}[2])']
        # Preserve the original EvalHarness instance identities rather than
        # inventing another ordering for the shared C++ random/metric state.
        instance = kind + ('_' + str(identity) if identity else '')
        instances.append(module + ' #(.' + kind.upper() + '_ID(64\'d' + str(identity) +
                         '),.CONFIG_STR(' + json.dumps(e['config']) + ')) ' + instance + '(' + ','.join(connections) + ');')
        count = (request + 31) // 32
        setters.append(f'case {i}: for(unsigned j=0;j<{count};++j) model.request_{i}[j]=words.at(j); '
                       f'model.request_{i}[{count-1}] &= {(1 << (request % 32))-1}u; break;')
        if response <= 32:
            readers.append(f'result[{i}].push_back(model.response_{i});')
        else:
            readers.append(f'for(unsigned j=0;j<{(response+31)//32};++j) result[{i}].push_back(model.response_{i}[j]);')
        configs.append('{noceval_kind::' + kind + ',' + json.dumps(e['request']) + ',' + json.dumps(e['response']) + '}')
    (output / 'NoCEvalSourceTop.sv').write_text('module NoCEvalSourceTop(\n' + ',\n'.join(ports) + '\n);\n' + '\n'.join(instances) + '\nendmodule\n')
    (output / 'noceval_access.h').write_text('#pragma once\n#include "VNoCEvalSourceTop.h"\n#include <vector>\n#include <cstdint>\n#include <stdexcept>\n' +
        f'constexpr unsigned noceval_endpoint_count={len(endpoints)};\n' +
        'static void noceval_set_request(VNoCEvalSourceTop &model,unsigned index,const std::vector<uint32_t> &words){switch(index){\n' +
        '\n'.join(setters) + '\ndefault:throw std::out_of_range("NoCEval endpoint index");}}\n' +
        'static std::vector<std::vector<uint32_t>> noceval_responses(VNoCEvalSourceTop &model){\n' +
        f'std::vector<std::vector<uint32_t>> result({len(endpoints)});\n' + '\n'.join(readers) + '\nreturn result;}\n')
    (output / 'noceval_endpoints.h').write_text('#pragma once\n#include "noceval_cycle_coordinator.h"\n' +
        'inline std::vector<noceval_endpoint> noceval_host_endpoints(){return {' + ','.join(configs) + '};}\n')
    assert all(digest(p) == h for p, h in pins.items())
    record = {'status': 'generated', 'input_sha256': pins, 'metadata': meta,
              'products': {p.name: digest(p) for p in output.iterdir() if p.is_file()},
              'scope': 'Literal TrafficEval wrappers with original IDs/config strings and instance names. '
                       'Original source and VPI/netrace required. Host callback order/positive-edge phase, '
                       'invalid payload policy and full-network equivalence require separate checks.',
              'full_matrix_complete': False}
    write_json(output / 'generation.json', record)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--metadata', type=Path, required=True)
    parser.add_argument('--annotations', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    generate(args.metadata, args.annotations, args.output)
