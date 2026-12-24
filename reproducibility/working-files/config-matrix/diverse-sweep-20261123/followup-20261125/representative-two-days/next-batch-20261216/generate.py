#!/usr/bin/env python3
"""Plan fresh FireSim compiler cases from immutable inputs and observed history."""
from collections import Counter, defaultdict
from functools import cache
import fcntl
from itertools import combinations, product
from pathlib import Path
import hashlib
import heapq
import json
import math
import os
import sys

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[5]
LOCAL = ROOT / '.local/config-matrix'
MAIN = OUT.parent
LAST = MAIN / 'next-batch-20261209'
SWEEP = MAIN.parent.parent
sys.path.insert(0, str(ROOT / 'automation/config_matrix'))
import matrix

AXES = tuple(a for a in matrix.AXES if a != 'nic_mode')
LEVELS = matrix.AXES
DEFAULTS = {a: values[0] for a, values in LEVELS.items()}
BOARDS = matrix.PLATFORMS
HOST_GIB = dict(corigin=8, f1=64, f2=64, nitefury=1, u200=16, u250=16,
                u280=16, v80=32, vcu118=4, vitis=16)
BASELINES = 'current-source-baseline-20261120'
ARA = 'ara-original-resource-other9-platform-baselines-20261123'
NIC_TARGETS = {'chipyard.LoopbackNICRocketConfig','chipyard.LoopbackNICLargeBoomV3Config'}
GROUPS = {
    'counter_and_thread_regressions': 'LeanGemminiPrintfRocket FireSimCIRCTInstrumentedRocket FireSimCIRCTThreadedQuadRocket FireSimLeanGemminiPrintfRocket',
    'chiplets_and_multicore': 'TripleChiplet QuadRocketSbusRingNoC ClusteredRocket DualSmallBoomV4 LargeBoomAndRocket DualRocket',
    'memory_and_coherence': 'OctoChannelBenchmark DualChannelBenchmark DefaultFP16 Hypervisor MemPortOnly BroadcastCoherenceRocket SbusBypassRocket PrefetchingRocket L1ScratchpadRocket MbusScratchpadOnlyRocket SbusScratchpadRocket',
    'accelerators_and_vector': 'GENV1024D128Shuttle MINV256D64Rocket REFV256D128M64Rocket DSPV512D128Shuttle FPGemminiRocket GemminiShuttle FFTRocket StreamingFIRRocket RadianceFuzzer RadianceEmulator',
    'bridges_and_io': 'MultiTSI2Rocket MultiUART2Rocket I2CRocket FireSimRocketMMIOOnly4GiBDRAM FireSimDmiRocket FireSimCVA6 MemtraceCore',
    'small_cores_and_trace': 'TinyRocket Sodor3StageSinglePort SodorUCode TraceGen NonBlockingTraceGenL2 BoomV3TraceGen NoCores',
    'unit_tests': 'ECCUnitTest PLRUUnitTest ScatterGatherTest PowerQueueTest',
}
FOCUS = {x+'Config':g for g,names in GROUPS.items() for x in names.split()}
FOCUS.update(dict.fromkeys('TLTestConfigMeshGD TLTestConfigBiRingCL TLTestConfigCrossbarGD TLTestConfigBypassGD AXI4TestConfig01 AXI4TestConfig03 EvalTestConfig03 EvalTestConfig04 TestConfigUniRingGD TestConfigBypassCL'.split(),'constellation'))
GROUPS['constellation'] = ' '.join(k for k,v in FOCUS.items() if v=='constellation')
BUDGET = 44 * 3600
WALL_LIMIT = 48 * 3600


def read(path):
    return json.loads(path.read_text())


def lines(path):
    with path.open() as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n')


def options(case):
    return tuple(case['settings'].get(axis, DEFAULTS[axis]) for axis in AXES)


def identity(case):
    t, p = case['target'], case['platform']
    nic = case['settings'].get('nic_mode', 'normal') if t in NIC_TARGETS else None
    return t, p, options(case), nic


def profile(board, settings):
    return '_'.join([settings[a] for a in AXES if settings[a]] + [BOARDS[board]])


def command(compiler, idx, meta, case):
    input_dir = Path(meta['cache_directory'])
    return [str(compiler), str(input_dir/'FireSim.fir'), '--annotation-file', str(input_dir/'FireSim.anno.json'),
            '--output-dir', str(OUT/'run'/f'case-{idx:05d}'/'candidate'), '--compile-baseline',
            '--platform-config', profile(case['platform'], case['settings']), '--output-filename-base',
            'FireSim-generated', '--nic-mode='+case['settings']['nic_mode']]


def llc_variant(memory):
    if memory.endswith('BankedLLC4MB'):
        return memory.removesuffix('BankedLLC4MB')+'LLC4MB'
    if memory.endswith('LLC4MB'):
        return memory.removesuffix('LLC4MB')
    return memory+'LLC4MB' if memory else None


def timing_model(memory):
    if not memory:
        return 'default'
    if memory.startswith('LBP'):
        return 'latency_pipe'
    return 'fcfs' if memory.startswith('FCFS') else 'frfcfs'


def capacity(annotations):
    regions = defaultdict(list)
    entries = []
    for anno in annotations:
        if anno.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel':
            key = anno['widgetConstructorKey']
            regions[key['memoryRegionName']].extend(key['axi4Edge']['address'])
            entries.append(key['memoryRegionName'])
    size = sum((max(a['base'] | a['mask'] for a in pool) - min(a['base'] for a in pool) + 4096)
               // 4096 * 4096 for pool in regions.values())
    return size, sorted(entries)


@cache
def frontend_digest(path):
    return matrix.digest(path) if path.is_file() else None


@cache
def pin(source, key, expected_receipt=None):
    receipt_path = source/'result.json'
    receipt = read(receipt_path)
    assert receipt['status'] == 'elaborated' and receipt['input_schema'] == matrix.INPUT_SCHEMA
    digest = matrix.digest(receipt_path)
    assert expected_receipt is None or digest == expected_receipt
    dest = OUT/'run/inputs'/key
    dest.mkdir(parents=True, exist_ok=True)
    recorded = receipt['products']
    assert {'FireSim.fir', 'FireSim.anno.json', 'FireSim.frontend.anno.json'} <= recorded.keys()
    for name, expected in {'result.json': digest, **recorded}.items():
        src, target = source/name, dest/name
        assert src.is_file() and not src.is_symlink() and matrix.digest(src) == expected, src
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            os.link(src, target)
        except FileExistsError:
            pass
        assert target.samefile(src) or matrix.digest(target) == expected
    argv = receipt.get('command', [])
    frontend = Path(argv[argv.index('-cp')+1]) if '-cp' in argv else None
    return dict(cache_directory=str(dest), cache_source=str(source), input_key=key,
                input_receipt_sha256=digest, input_sha256=recorded,
                compose=receipt['configs'], frontend=str(frontend) if frontend else None,
                frontend_sha256=frontend_digest(frontend) if frontend else receipt.get('frontend_sha256'))


