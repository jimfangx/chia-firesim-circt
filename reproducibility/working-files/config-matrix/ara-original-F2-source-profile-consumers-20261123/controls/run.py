from pathlib import Path
import hashlib
import json
import subprocess

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
verilator = root / '.conda-env/bin/verilator'
D = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
body = '''module ProfileProbe(input logic[1:0] d, output logic[1:0] o);
typedef enum logic[1:0] {A=0,B=1} e_t;
e_t state;
assign state=d;
assign o=state;
endmodule
'''
cases = []
for name, text, configured, expected in [
    ('original-enum-error', body, False, 'ENUMVALUE'),
    ('original-source-region-configured', body, True, None),
    ('outside-region-rejects', '\n' * 20 + body, True, 'ENUMVALUE'),
    ('bad-pin-inside-region-rejects', body.replace('assign o=state;', 'Known child(.missing(d));')
     + 'module Known(input logic[1:0] actual); endmodule\n', True, 'PINNOTFOUND'),
]:
    directory = out / name
    directory.mkdir(exist_ok=False)
    source = directory / 'probe.sv'
    source.write_text(text)
    config = directory / 'source-rule.vlt'
    config.write_text('`verilator_config\nlint_off -rule ENUMVALUE -file ' + json.dumps(str(source)) + ' -lines 1-6\n')
    command = [str(verilator), *([str(config)] if configured else []), '--lint-only',
               '--top-module', 'ProfileProbe', '-Wno-fatal', str(source)]
    run = subprocess.run(command, cwd=root, capture_output=True, text=True)
    log = directory / 'lint.log'
    log.write_text(run.stdout + run.stderr)
    assert (run.returncode == 0) == (expected is None), run.stderr
    assert expected is None or ('%Error-' + expected) in run.stderr
    cases.append(dict(name=name, command=command, returncode=run.returncode,
                      expected_error=expected, input_sha256={str(p): D(p) for p in [source, config, log]}))
original_make = root / 'generators/ara/ara/hardware/Makefile'
for rule in ['ENUMVALUE', 'BLKANDNBLK', 'COMBDLY']:
    assert '-Wno-' + rule in original_make.read_text()
previous = root / '.local/config-matrix/radiance-source-verilator-profile-20261122/controls/verification.json'
p = json.loads(previous.read_text())
assert p['status'] == 'passed_source_profile_region_boundary_and_structural_negative_controls'
assert [c['returncode'] == 0 for c in p['cases']] == [False, True, False, False]
record = dict(status='passed_original_Ara_source_diagnostic_region_and_structural_controls',
              input_sha256={str(p): D(p) for p in [Path(__file__), verilator, original_make, previous]},
              cases=cases, reused_BLKANDNBLK_boundary_control_sha256=D(previous),
              scope='Actual enum conversion is rejected without the original source rule, admitted only inside its configured source region, rejected outside it, and a structural pin fault inside that region still fails. Original Ara Makefile declares all3selected source diagnostic settings; separate prior real-tool BLKANDNBLK boundary controls retained. No source/hardware edits or global suppression.',
              full_matrix_complete=False)
(out / 'verification.json').write_text(json.dumps(record, indent=2) + '\n')
print(record['status'], flush=True)
