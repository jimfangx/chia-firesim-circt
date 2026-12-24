from pathlib import Path
import fcntl
import hashlib
import json
import os
import sys

root = Path('/scratch/jfx/fsim-circt')
base = root / '.local/config-matrix'
out = Path(__file__).resolve().parent
sys.path.insert(0, str(root / 'automation/config_matrix'))
import chipyard_matrix
import matrix

load = lambda p: json.loads(Path(p).read_text())
D = matrix.digest
sources = base / 'tacit-shuttle-context-relative-20261123'
original = load(sources / 'class-parity/verification.json')
fixed = load(sources / 'fixed/entry-parity.json')
assert original['status'] == 'passed_original_source_JAR_identity_except_two_JVM_debug_line_tables'
assert fixed['status'] == 'passed_only_ShuttleCore_class_changed'
assert fixed['changed_entries'] == ['shuttle/exu/ShuttleCore.class']
selected = ['chipyard.TacitRocketConfig', 'chipyard.TacitShuttleConfig', 'chipyard.ShuttleConfig']
env = dict(os.environ)
env['RISCV'] = str(root / '.conda-env/riscv-tools')
env['PATH'] = str(root / '.conda-env/bin') + ':' + env['RISCV'] + '/bin:' + env.get('PATH', '')
pins = {str(p): D(p) for p in [Path(__file__), sources / 'class-parity/verification.json',
                              sources / 'fixed/entry-parity.json']}
record = dict(status='running', input_sha256=pins, cases=[],
              scope='Original parent and exact canonical-source missing-context repair for Tacit Rocket, Tacit Shuttle and ordinary Shuttle control. Original canonical source preserves every executable class byte and constant pool, with two explicitly recorded JVM debug line tables differing; fixed JAR changes only ShuttleCore.class. Preserve all target Config recipes and use pinned frontend supervisor, resource snapshot and adaptation checks. Hardware fidelity and native recovery remain separate.',
              full_matrix_complete=False)


def save():
    assert all(D(p) == h for p, h in pins.items())
    matrix.write_json(out / 'elaboration-verification.json', record)


save()
for variant, inventory in [('parent', base / 'ara-comments-preserved-20261123/inventory.json'),
                            ('fixed', sources / 'fixed/inventory.json')]:
    manifest = load(inventory)
    assert D(manifest['frontend']) == manifest['frontend_sha256']
    chipyard_matrix.verify_sources(manifest, matrix.sources)
    pins[str(inventory)] = D(inventory)
    pins[manifest['frontend']] = manifest['frontend_sha256']
    targets = [t for t in manifest['targets'] if t['name'] in selected]
    assert len(targets) == 3
    for target in targets:
        key = matrix.input_identity(manifest, target)
        directory = out / variant / 'inputs' / key
        receipt = directory / 'result.json'
        assert not receipt.exists()
        command = [manifest['java'], '-Xmx4G', '-cp', manifest['frontend'], 'chipyard.Generator',
                   '--target-dir', str(directory), '--name', 'FireSim',
                   '--top-module', 'firechip.chip.FireSim', '--configs', ','.join(target['configs'])]
        with (base / 'frontend.lock').open('w') as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            run = matrix.execute(command, directory, 604800, env)
            extra, resources = {}, []
            if run['returncode'] == 0:
                extra, resources = matrix.snapshot_blackboxes(directory)
        products = {p: D(directory / p) for p in ['FireSim.fir', 'FireSim.anno.json']
                    if (directory / p).is_file() and (directory / p).stat().st_size}
        good = run['returncode'] == 0 and len(products) == 2
        products.update(extra)
        run.update(target=target['name'], configs=target['configs'], products=products,
                   input_schema=matrix.INPUT_SCHEMA, resources=resources,
                   status='elaborated' if good else 'elaboration_failed')
        matrix.write_json(receipt, run)
        adaptation = matrix.adaptation_error(directory) if good else None
        record['cases'].append(dict(variant=variant, target=target['name'], status=run['status'],
                                    receipt=str(receipt), receipt_sha256=D(receipt), adaptation_error=adaptation))
        save()
        print(variant, target['name'], run['status'], adaptation, flush=True)
        assert good and not adaptation
record['status'] = 'passed_both_original_and_context_fixed_three_target_elaborations'
save()
