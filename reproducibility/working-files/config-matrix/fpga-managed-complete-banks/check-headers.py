from pathlib import Path
import datetime, hashlib, json, subprocess
r = Path.cwd()
w = r/'.local/config-matrix/fpga-managed-complete-banks'
b = r/'.local/goldengate-circt-tests'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
build = json.loads((w/'cmake-build.json').read_text()); assert build['returncode'] == 0 and build['unchanged_during_build']
old = json.loads((w/'commands.json').read_text())
compile = [x.replace(str(w/'production-probe.cpp'),str(w/'check-headers.cpp')).replace(str(w/'probe.o'),str(w/'headers.o')) for x in old[0]]
link = [x.replace(str(w/'probe.o'),str(w/'headers.o')) if x != str(w/'production-probe') else str(w/'check-headers') for x in old[-1]]
for stage, command in [('headers-compile',compile),('headers-link',link)]:
    with (w/(stage+'.log')).open('w') as log:
        p = subprocess.run(command,cwd=b,stdout=log,stderr=subprocess.STDOUT)
    assert p.returncode == 0,(stage,(w/(stage+'.log')).read_text()[-2500:])
binary_sha256 = sha(w/'check-headers')
legacy = json.loads((w/'legacy-reference.json').read_text()); assert legacy['passed'] and sha(legacy['late_ir']) == legacy['late_ir_sha256']
command = [str(w/'check-headers'),str(w/'production.mlir'),str(w/'drivers'),json.loads((w/'legacy-reference.json').read_text())['late_ir']]
with (w/'headers.log').open('w') as log:
    p = subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode == 0,(w/'headers.log').read_text()[-2000:]
print((w/'headers.log').read_text(),flush=True)
products = [(w/'drivers.trace.const.h',r/'.local/config-matrix/fpga-managed-trace-header/trace-driver.const.h'),
            (w/'drivers.print.const.h',r/'.local/config-matrix/fpga-managed-trace-routing/print-driver.const.h'),
            (w/'drivers.decoders.h',r/'.local/config-matrix/fpga-managed-trace-routing/print-driver.decoders.h'),
            (w/'production.engine.const.h',r/'.local/config-matrix/fpga-managed-trace-routing/production.engine.const.h')]
for a,b in products: assert a.read_bytes() == b.read_bytes(),a
proof = dict(passed=True,scope='Actual CMake Main implementation objects validate raw Print and TracerV drivers after connecting twelve real widget banks. Existing engine, Print and TracerV collateral is byte-identical to the prior validated allocation/ABI checkpoints. All twelve control banks are connected; full platform and remaining driver integration are separate.',
    commands=[compile,link,command],binary_sha256=binary_sha256,
    byte_identical_products={str(a):sha(a) for a,b in products},
    source_sha256=sha(w/'check-headers.cpp'),input_sha256=sha(w/'production.mlir'),reference_sha256=sha(command[3]),complete_bank_definitions_match_legacy=True,no_imported_catalog_definitions=True,complete_control_binding_validated=True,
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'header-verification.json').write_text(json.dumps(proof,indent=2)+'\n')
print('Twelve real banks: engine/Print/Trace headers remain byte-identical; read-only driver validation passed',flush=True)
