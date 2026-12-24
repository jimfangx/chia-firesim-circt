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
    'compiler_gaps': 'RadianceFP16ClusterSyn Radiance8B8WFP16Cluster RadianceClusterSyn RadianceClusterSmem16K FireSimLargeBoomSV39Cospike',
    'vcu118_gaps': 'QuadChannelRocket QuadChannelBenchmark MempressRocket',
    'vitis_gaps': 'MultiUART2Rocket MultiSimSymmetricChipletRocket MultiSimMultiLinkSymmetricChipletRocket TripleChiplet BoomV3TraceGen BoomV4TraceGen NonBlockingTraceGenL2 NonBlockingTraceGenL2Ring TraceGen SmallBoomV4',
    'control_capacity': 'OctoChannelBenchmark',
    'instrumentation': 'LeanGemminiPrintfRocket FireSimCIRCTInstrumentedRocket FireSimCIRCTThreadedQuadRocket FireSimLeanGemminiPrintfRocket',
    'network': 'SharedNoC SbusMeshNoC SbusRingNoC FireSimQuadRocketSbusRingNoC',
    'cores': 'DualLargeBoomAndDualRocket DualLargeBoomAndSingleRocket MediumBoomV4 SmallBoomV3 LargeBoomV3 Shuttle3Wide Shuttle SimBlockDeviceMegaBoomV3 Sodor1Stage Sodor2Stage Sodor3Stage',
    'vector_and_accelerators': 'ReRoCCManyGemmini GENV128D128Shuttle GENV512D128Shuttle GENV512D256Shuttle MINV64D64Rocket MINV128D64Rocket REFV128D128Rocket REFV256D256Shuttle REFV512D256M128Shuttle REFV512D512Shuttle REFV512D256Rocket FireSimREFV256D128Rocket',
    'bridges_and_chiplets': 'ComputeChiplet1 ComputeChiplet2 IOChiplet LLCChiplet UARTTSIRocket MMIORocket FireSimRocket1GiBDRAM FireSimRocket4GiBDRAM FireSimRocketMMIOOnly1GiBDRAM GCDTLRocket StreamingPassthroughRocket NonBlockingTraceGen',
    'rocket_library': 'Cluster DefaultB DefaultFPGA DefaultRV32B DualCore RoccExample SingleChannelBenchmark',
}
FOCUS = {x+'Config':g for g,names in GROUPS.items() for x in names.split()}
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


def platform_flags(t, b):
    name=t.split('.')[-1]
    if name=='OctoChannelBenchmarkConfig' and b=='vitis':
        return ['--control-address-bits=13']
    if b=='vcu118' and FOCUS[name] in ('control_capacity','vcu118_gaps'):
        return ['--host-memory-id-reuse=2,7']
    return []


def command(compiler, idx, meta, case):
    input_dir = Path(meta['cache_directory'])
    return [str(compiler), str(input_dir/'FireSim.fir'), '--annotation-file', str(input_dir/'FireSim.anno.json'),
            '--output-dir', str(OUT/'run'/f'case-{idx:05d}'/'candidate'), '--compile-baseline',
            '--platform-config', profile(case['platform'], case['settings']), '--output-filename-base',
            'FireSim-generated', '--nic-mode='+case['settings']['nic_mode']] + platform_flags(case['target'],case['platform'])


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


