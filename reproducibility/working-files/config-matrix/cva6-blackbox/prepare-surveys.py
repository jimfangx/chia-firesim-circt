from pathlib import Path
import datetime
import json
import os
import sys

root = Path.cwd()
sys.path.insert(0, str(root / 'automation/config_matrix'))
import matrix

work = root / '.local/config-matrix/cva6-blackbox'
proof = json.loads((work / 'verification.json').read_text())
assert proof['passed']
compiler = json.loads((work / 'compiler.json').read_text())
assert matrix.digest(compiler['path']) == compiler['sha256'] == proof['compiler']['sha256']
manifest_path = root / '.local/config-matrix/multi-tsi/catalog/inventory.json'
manifest = json.loads(manifest_path.read_text())
assert matrix.digest(manifest['frontend']) == manifest['frontend_sha256']
sources = [root / '.local/config-matrix' / name for name in [
    'baseline-corigine-fased-ddr-mmio-current', 'baseline-other-platforms-fased-ddr-mmio-current', 'baseline-corigine-fased-headers-current', 'baseline-other-platforms-fased-headers-current',
    'multi-tsi/initial-native', 'baseline-corigine-fased-xbar-current', 'baseline-other-platforms-fased-xbar-current']]
for label, previous_command, destination_name in [
    ('named', 'named-survey-command.json', 'baseline-corigine-cva6-current'),
    ('other-platform', 'other-platform-survey-command.json', 'baseline-other-platforms-cva6-current')]:
    destination = root / '.local/config-matrix' / destination_name
    assert not destination.exists(), destination
    rows = []
    for target in manifest['targets']:
        if target['eligibility'] == 'excluded':
            continue
        key = matrix.input_identity(manifest, target)
        for source_root in sources:
            source = source_root / 'inputs' / key
            receipt = source / 'result.json'
            if not receipt.exists():
                continue
            d = json.loads(receipt.read_text())
            assert d['target'] == target['name'] and d['configs'] == target['configs']
            assert d['input_schema'] == matrix.INPUT_SCHEMA
            assert d['status'] in ['elaborated', 'elaboration_failed']
            output = destination / 'inputs' / key
            output.mkdir(parents=True)
            for n, h in d['products'].items():
                p = source / n
                assert p.resolve().is_relative_to(source.resolve()) and matrix.digest(p) == h
                q = output / n
                q.parent.mkdir(parents=True, exist_ok=True)
                os.link(p, q)
            for n in ['result.json', 'stdout.log', 'stderr.log']:
                p = source / n
                if p.is_file():
                    os.link(p, output / n)
            rows.append(dict(target=target['name'], identity=key, source_receipt=str(receipt),
                source_receipt_sha256=matrix.digest(receipt), destination=str(output),
                status=d['status'], products=d['products']))
            break
    matrix.write_json(work / (label + '-source-cache-reuse.json'), dict(
        inventory=str(manifest_path), inventory_sha256=matrix.digest(manifest_path),
        frontend_sha256=manifest['frontend_sha256'], source_receipts=rows,
        scope='Completed immutable source receipts from the identical frozen frontend and target/config identity only. All inventoried eligible targets remain selected, including cached failures; no compiler rows or products are copied.'))
    command = json.loads((root / '.local/config-matrix/multi-fased-headers' / previous_command).read_text())
    command[command.index('--compiler') + 1] = compiler['path']
    command[command.index('--output') + 1] = str(destination)
    matrix.write_json(work / (label + '-survey-command.json'), command)
    print(label, len(rows), 'source receipts; command prepared', flush=True)
