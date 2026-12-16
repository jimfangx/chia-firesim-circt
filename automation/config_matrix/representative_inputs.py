#!/usr/bin/env python3
"""Compare elaborated FireSim inputs for platform and option coverage."""

import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

MODULE = re.compile(rb'^  (module|extmodule) (\S+)\s*:')
INSTANCE = re.compile(rb'^\s+inst (\S+) of (\S+)(?:\s|$)')
CIRCUIT = re.compile(rb'^circuit (\S+)\s*:')
LOCATION = re.compile(rb' @\[[^\]]*\]')
REF = re.compile(r'^~[^|]+\|[^>]+>(.*)$')
SUFFIX = re.compile(r'_\d+$')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def hashed_file(path):
    data = path.read_bytes()
    return data, hashlib.sha256(data).hexdigest()


def normalize(value, owner=None):
    if isinstance(value, list):
        return [normalize(item, owner) for item in value]
    if isinstance(value, dict):
        clock = 'multiplier' in value and 'divisor' in value
        return {key: normalize(item, owner) for key, item in value.items() if not (clock and key == 'name')}
    if isinstance(value, str) and owner and value.startswith(owner + '>') and (ref := REF.match(value)):
        return ref[1]
    return value


def topology(path, expected, bridge_modules):
    current = None
    circuit = None
    definitions = {}
    hasher = hashlib.sha256()
    with path.open('rb') as stream:
        for raw in stream:
            hasher.update(raw)
            if raw.startswith(b'circuit ') and (match := CIRCUIT.match(raw)):
                circuit = match[1]
            elif raw.startswith((b'  module ', b'  extmodule ')):
                match = MODULE.match(raw)
                if not match or match[2] in definitions:
                    raise ValueError('Unexpected module definition')
                current = ([], [], set())
                definitions[match[2]] = match[1] == b'extmodule', current
            elif current is not None:
                line = raw.lstrip()
                if line.startswith(b'inst '):
                    match = INSTANCE.match(raw)
                    if not match:
                        raise ValueError('Unrecognized FIRRTL instance')
                    current[0].append(match[2])
                elif current is not None and line.startswith(
                    (b'input ', b'output ', b'defname =', b'parameter ')
                ):
                    current[1].append(LOCATION.sub(b'', line).strip().decode())
                elif line.startswith((b'mem ', b'smem ', b'cmem ', b'attach(', b'regreset ')):
                    current[2].add(line.split(maxsplit=1)[0].split(b'(')[0].decode())
                elif line.startswith((b'read-latency =>', b'write-latency =>', b'read-under-write =>')):
                    current[2].add(LOCATION.sub(b'', line).strip().decode())
    if hasher.hexdigest() != expected or circuit not in definitions:
        raise ValueError('FIRRTL hash or top changed')

    order, surveyed, stack = [], set(), set()

    def visit(name):
        if name in surveyed:
            return
        if name in stack or name not in definitions:
            raise ValueError('Cyclic or unresolved elaboration')
        stack.add(name)
        for child in definitions[name][1][0]:
            visit(child)
        stack.remove(name)
        surveyed.add(name)
        order.append(name)

    visit(circuit)
    instances = Counter({circuit: 1})
    memory = set()
    external = []
    chip_tops = 0
    for name in reversed(order):
        is_external, (children, ports, features) = definitions[name]
        for child in children:
            instances[child] += instances[name]
        memory.update(features)
        if SUFFIX.sub('', name.decode()) == 'ChipTop':
            chip_tops += instances[name]
        if is_external and name not in bridge_modules:
            external.append((SUFFIX.sub('', name.decode()), ports, instances[name]))
    external.sort()
    return definitions, instances, sorted(memory), external, chip_tops


def module_name(target):
    if not isinstance(target, str) or not re.fullmatch(r'~[^|]+\|[^/>]+', target):
        raise ValueError(f'Unrecognized bridge target: {target}')
    return target.split('|')[1].encode()


def signature(receipt, row):
    root = receipt.parent
    products = row['products']
    anno_bytes, anno_hash = hashed_file(root / 'FireSim.anno.json')
    if anno_hash != products['FireSim.anno.json']:
        raise ValueError('Annotation input changed')
    annos = json.loads(anno_bytes)
    bridges = [anno for anno in annos if anno['class'].endswith('.BridgeAnnotation')]
    bridge_modules = {module_name(anno['target']) for anno in bridges}
    definitions, instances, memory, external, chip_tops = topology(
        root / 'FireSim.fir', products['FireSim.fir'], bridge_modules
    )
    if not any(anno['widgetClass'] not in {
        'midas.widgets.ClockBridgeModule', 'midas.widgets.PeekPokeBridgeModule', 'midas.widgets.ResetPulseBridgeModule',
    } and instances[module_name(anno['target'])] for anno in bridges):
        raise ValueError('No observable original DUT bridge')
    contracts = []
    widget_instances = Counter()
    for anno in bridges:
        name = module_name(anno['target'])
        if name not in definitions:
            raise ValueError('Annotated bridge module is missing')
        widget = anno['widgetClass']
        widget_instances[widget] += instances[name]
        contracts.append(digest({
            'annotation': normalize({key: value for key, value in anno.items() if key != 'target'}, anno['target']),
            'port_types': definitions[name][1][1], 'instances': instances[name],
        }))
    counters = Counter(bool(a.get('coverGenerated')) for a in annos if a['class'].endswith('.AutoCounterFirrtlAnnotation'))
    resources = []
    for name, expected in products.items():
        if name.startswith('blackboxes/'):
            _, actual = hashed_file(root / name)
            if actual != expected:
                raise ValueError('External resource input changed')
            resources.append((Path(name).name, expected))
    controls = {
        'annotation_kinds': sorted({a['class'] for a in annos}),
        'inline_blackbox_inputs': sorted(digest(normalize({k: v for k, v in a.items() if k != 'target'}))
                                        for a in annos if a['class'].endswith('.BlackBoxInlineAnno')),
        'model_roles': sorted((a['class'], SUFFIX.sub('', a.get('target', '').split('|')[-1].split('>')[0]))
                              for a in annos if any(tag in a['class'] for tag in ('MemModelAnnotation', 'MultiThreadingAnnotation', 'FAMEModelAnnotation'))),
        'counter_scale': [counters[flag].bit_length() for flag in (False, True)],
    }
    contract = {
        'bridges': contracts, 'external_definitions': external, 'resources': sorted(resources),
        'memory_features': memory, 'chip_tops': chip_tops, 'transform_controls': controls,
    }
    return {
        'signature': digest(contract), 'widget_instances': dict(sorted(widget_instances.items())),
        'bridge_contracts': contracts, 'chip_tops': chip_tops, 'memory_features': memory,
        'external_definitions': [item[0] for item in external], 'resources': sorted(resources),
    }


def main(args):
    inventory = json.loads(args.inventory.read_text())
    targets = {item['name']: item['configs'] for item in inventory['targets'] if item['eligibility'] != 'excluded'}
    candidates = defaultdict(list)
    for receipt in args.results.glob('*/inputs/*/result.json'):
        try:
            data, digest_hash = hashed_file(receipt)
            row = json.loads(data)
            target = row.get('target')
            if target not in targets or row.get('configs') != targets[target] or row.get('status') != 'elaborated':
                continue
            command = row.get('command', [])
            frontend = command[command.index('-cp') + 1] if '-cp' in command else None
            rank = frontend == inventory['frontend'], receipt.stat().st_mtime_ns
            candidates[target].append((rank, str(receipt), row, digest_hash, frontend))
        except (FileNotFoundError, json.JSONDecodeError):
            continue
    observations, unresolved = {}, {}
    for target in sorted(targets):
        errors = []
        for _, receipt, row, receipt_sha, frontend in sorted(candidates[target], reverse=True):
            try:
                evidence = signature(Path(receipt), row)
            except (FileNotFoundError, KeyError, ValueError) as error:
                errors.append(str(error))
                continue
            observations[target] = {
                **evidence, 'input_receipt': receipt, 'input_receipt_sha256': receipt_sha,
                'frontend': frontend, 'products': row['products'],
            }
            break
        else:
            unresolved[target] = sorted(set(errors)) or ['No successful elaboration with the declared composition']
        if (len(observations) + len(unresolved)) % 25 == 0:
            print(f'{len(observations)} signatures, {len(unresolved)} unresolved', flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps({'observations': observations, 'unresolved': unresolved}, indent=2) + '\n')
    print(f'{len(observations)} classified designs, {len(set(o["signature"] for o in observations.values()))} distinct signatures, {len(unresolved)} unresolved', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventory', required=True, type=Path)
    parser.add_argument('--results', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    main(parser.parse_args())
