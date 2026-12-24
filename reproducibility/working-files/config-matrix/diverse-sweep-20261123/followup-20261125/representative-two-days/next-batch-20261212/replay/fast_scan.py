#!/usr/bin/env python3
"""Audit live generated FASED architecture, separately from runtime behavior.

This checks the declared module graph reachable from FPGATop and the generated
FASED driver register map. It does not prove DRAM timings or capacity behavior.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re


MEMORIES = (
    '', 'LBP32R32W', 'LBP32R32WLLC4MB', 'FCFS16GBQuadRank',
    'FCFS16GBQuadRankLLC4MB', 'FRFCFS16GBQuadRank',
    'FRFCFS16GBQuadRankLLC4MB', 'FCFS8GBQuadRank',
    'FCFS8GBQuadRankLLC4MB', 'FRFCFS8GBQuadRank',
    'FRFCFS8GBQuadRankLLC4MB', 'FRFCFS64GBQuadRank',
    'FRFCFS64GBQuadRankLLC4MB', 'FRFCFS64GBQuadRankBankedLLC4MB',
    'FRFCFS16GBQuadRankBankedLLC4MB',
)


def architecture(rtl, header, memory, applicable=True, expected_models=1):
    assert memory in MEMORIES, ('Unsupported memory selection', memory)
    # Compiler output has unparameterized, line-delimited module definitions.
    # Require unique definitions and traverse actual instance statements, so an
    # unused matching definition cannot satisfy the architecture check.
    definitions = list(re.finditer(r'^module\s+([A-Za-z_][\w$]*)\s*\(', rtl, re.M))
    modules = {}
    endmodule = re.compile(r'^endmodule\b', re.M)
    for definition in definitions:
        name = definition[1]
        assert name not in modules, ('Duplicate generated module', name)
        end = endmodule.search(rtl, definition.end())
        assert end is not None, ('Missing module end', name)
        modules[name] = rtl[definition.end():end.start()]
    assert 'FPGATop' in modules
    # A lookahead avoids consuming a subsequent line when a token does not
    # name a module. Resolve the type with dictionary membership.
    instance = re.compile(r'^[ \t]*(?=([A-Za-z_][\w$]*)\s+([A-Za-z_][\w$]*)\s*\()', re.M)
    graph = {name: {m[1] for m in instance.finditer(body) if m[1] in modules}
             for name, body in modules.items()}
    live, pending = set(), ['FPGATop']
    while pending:
        name = pending.pop()
        if name not in live:
            live.add(name)
            pending.extend(graph[name] - live)
    fased = {n for n in live if n.startswith('GGFASED')}
    constructor = 'registry.add_widget(new FASEDMemoryTimingModel('
    starts = [match.start() for match in re.finditer(re.escape(constructor), header)]
    constructors = len(starts)
    if not applicable:
        assert not fased and constructors == 0, 'Unexpected live FASED model'
        return dict(applicable=False, live_FASED_modules=[], driver_constructors=0)
    assert expected_models > 0 and fased and constructors == expected_models, (
        'Unexpected FASED model or driver count', expected_models, constructors)
    fcfs = memory.startswith('FCFS')
    frfcfs = memory.startswith('FRFCFS')
    llc = 'LLC' in memory
    banked = 'BankedLLC' in memory
    assert ('GGFASEDFCFSCommandScheduler' in fased) == fcfs
    assert ('GGFASEDFRFCFSCommandScheduler' in fased) == frfcfs
    llc_models = {name for name in fased if re.fullmatch(r'GGFASEDLLCModel(?:_\d+)?', name)}
    assert bool(llc_models) == llc
    live_banks = {name for name in fased if name.startswith('GGFASEDLLCModel_Bank')}
    audited_banks = set()
    if banked:
        for name in llc_models:
            banks = [(m[1], m[2]) for m in instance.finditer(modules[name]) if m[1] in live_banks]
            assert len(banks) == 2, ('Expected two bank instances in', name)
            for bank_index in (0, 1):
                assert any(re.fullmatch(rf'GGFASEDLLCModel_Bank{bank_index}(?:_\d+)?', module)
                           and label == f'llc_bank_{bank_index}' for module, label in banks)
            audited_banks.update(module for module, _ in banks)
    assert audited_banks == live_banks, 'Unexpected banked LLC module'
    latency = not (fcfs or frfcfs)
    assert any(n.startswith('GGFASEDLatencyPipeTimingModel') for n in fased) == (latency and llc)
    assert ('GGFASEDLatencyRegisters' in fased) == (latency and not llc)
    # Check generated driver programming agrees with the live implementation.
    driver_maps = []
    for start, next_start in zip(starts, starts[1:] + [len(header)]):
        end = min(header.index('#endif', start), next_start)
        registers = set(re.findall(r'std::string\("([^"]+)"\)', header[start:end]))
        assert ('schedulerWindowSize' in registers) == frfcfs
        assert ('transactionQueueDepth' in registers) == frfcfs
        assert ('openPagePolicy' in registers) == (fcfs or frfcfs)
        assert any(n.startswith('llc') for n in registers) == llc
        assert ('readMaxReqs' in registers) == latency
        assert ('writeMaxReqs' in registers) == latency
        driver_maps.append(registers)
    return dict(applicable=True, live_FASED_modules=sorted(fased),
                driver_constructors=constructors, scheduler='fcfs' if fcfs else 'frfcfs' if frfcfs else 'latency_pipe',
                LLC=llc, LLC_banks=2 if banked else 1 if llc else 0,
                driver_registers=sorted(set.intersection(*driver_maps)))


def audit(candidate, memory, applicable=True, expected_models=1):
    candidate = Path(candidate)
    rtl, header = candidate / 'FireSim-generated.sv', candidate / 'FireSim-generated.const.h'
    result = architecture(rtl.read_text(), header.read_text(), memory, applicable, expected_models)
    result.update(status='passed_live_FASED_architecture_and_driver_map', memory=memory,
                  input_sha256={str(p.resolve()): hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in [rtl, header, Path(__file__)]},
                  scope='Generated FPGATop-reachable scheduler, latency model, LLC bank structure and driver register selection only; no DRAM timing, address capacity, runtime or wholematrix correctness claim.')
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--memory', choices=MEMORIES, required=True)
    parser.add_argument('--not-applicable', action='store_true')
    parser.add_argument('--expected-models', type=int, default=1)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = audit(args.candidate, args.memory, not args.not_applicable, args.expected_models)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(result['status'])
