from pathlib import Path
import datetime, hashlib, json, os, re, subprocess
r = Path.cwd()
w = r / '.local/config-matrix/fpga-managed-trace-header'
out = w / 'print-first'
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
run = json.loads((out/'run.json').read_text())
assert run['returncode'] == 0
source_rows = [line.split('\t')[0] for line in (out/'production.sources.tsv').read_text().splitlines()]
assert source_rows == ['PRINTBRIDGEMODULE_0_to_cpu_stream', 'TRACERVBRIDGEMODULE_0_to_cpu_stream']
reference = json.loads((r/'.local/config-matrix/fpga-managed-control/reference-scalac.json').read_text())
oracle = out/'original-allocation'
oracle.mkdir(exist_ok=True)
source_command = [reference['command'][0], '-Xmx3G', '-cp', reference['runtime_classpath'],
    'GenerateFPGAManagedControlReference', str(oracle), '25', '12',
    str(out/'production.registration.tsv'), str(out/'production.sources.tsv')]
env = dict(os.environ)
env['PATH'] = str(r/'.conda-env/bin') + ':' + env.get('PATH', '')
with (out/'original-allocation.log').open('w') as log:
    p = subprocess.run(source_command, stdout=log, stderr=subprocess.STDOUT, env=env)
assert p.returncode == 0, (out/'original-allocation.log').read_text()[-2000:]
matches = re.findall(r'\[\s*([0-9a-f]+),\s*([0-9a-f]+)\]:\s*(\w+)', (out/'original-allocation.log').read_text())
regions = [dict(name=name,start=int(start,16),size=int(end,16)-int(start,16)+1) for start,end,name in matches]
native = [dict(name=name,start=int(start),size=int(size)) for name,start,size in
          (line.split('\t') for line in (out/'production.regions.tsv').read_text().splitlines())]
assert regions == native and len(regions) == 12
(out/'original-allocation.json').write_text(json.dumps(dict(passed=True,regions=regions,command=source_command),indent=2)+'\n')
commands = json.loads((w/'commands.json').read_text())
compile = [x.replace(str(w/'header-probe.cpp'),str(w/'emit-header.cpp')).replace(str(w/'probe.o'),str(w/'emit.o')) for x in commands[0]]
link = [x.replace(str(w/'probe.o'),str(w/'emit.o')) if x != str(w/'header-probe') else str(w/'emit-header') for x in commands[-1]]
for stage, cmd in [('emit-compile',compile),('emit-link',link)]:
    with (w/(stage+'.log')).open('w') as log:
        p = subprocess.run(cmd,cwd=r/'.local/goldengate-circt-tests',stdout=log,stderr=subprocess.STDOUT)
    assert p.returncode == 0, (stage,(w/(stage+'.log')).read_text()[-2000:])
command = [str(w/'emit-header'),str(out/'production.mlir'),str(out/'trace-driver.const.h')]
with (out/'header.log').open('w') as log:
    p = subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode == 0, (out/'header.log').read_text()[-2000:]
records = json.loads((out/'trace-driver.const.h.expected.json').read_text())
assert len(records)==1 and records[0]['index']==0 and records[0]['stream']==1
expected = records[0]
region = next(row for row in regions if row['name']=='TracerVBridgeModule_0')
expected['mmio'] = [region['start']+4*i for i in range(15)]
(out/'trace-driver.json').write_text(json.dumps(dict(passed=True,expectedConstructor=expected),indent=2)+'\n')
p = subprocess.run(['python3',str(w/'check-constructor.py'),str(out),str(out/'original-allocation.json')],env=env)
assert p.returncode == 0
proof = dict(passed=True,scope='Actual Print-first registration replay. The original Scala HasWidgets map agrees for all twelve regions; actual runtime TracerV constructor uses widget0 and stream1, independently of Print stream0.',
    source_stream_order=source_rows,commands=[source_command,compile,link,command],
    evidence_sha256={str(p):sha(p) for p in [out/'production.mlir',out/'production.json',out/'production.registration.tsv',out/'production.sources.tsv',out/'original-allocation.json',out/'trace-driver.const.h',out/'constructor-verification.json',Path(__file__)]},
    completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'print-first-verification.json').write_text(json.dumps(proof,indent=2)+'\n')
print('Print-first actual TracerV: widget0 uses stream1; all 12 original Scala regions agree',flush=True)
