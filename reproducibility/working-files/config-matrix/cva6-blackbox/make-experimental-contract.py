from pathlib import Path
import hashlib
import json
import re

root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox'
prior=root/'.local/config-matrix/multi-fased-ddr-mmio/next-boundaries/cva6'
failure=json.loads((prior/'result.json').read_text())
receipt=json.loads(Path(failure['original_receipt']).read_text())
source_root=Path(receipt['input_dir'])
fir=source_root/'FireSim.fir'
source=source_root/next(name for name in receipt['inputs'] if name.endswith('CVA6CoreBlackbox.preprocessed.sv'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert sha(source)==receipt['inputs'][str(source.relative_to(source_root))]
text=fir.read_text();begin=text.index('  extmodule CVA6CoreBlackbox :');end=text.index('\n  module ',begin);body=text[begin:end]
ports=[]
for direction,name,kind,width in re.findall(r'^    (input|output) (\w+) : (UInt|SInt|Clock|AsyncReset|Reset)(?:<(\d+)>)?$',body,re.M):
    ports.append(dict(name=name,direction=direction,type=kind,width=int(width) if width else 1))
parameters=[dict(name=name,value=value) for name,value in re.findall(r'^    parameter (\w+) = (\d+)$',body,re.M)]
assert len(ports)==54 and len(parameters)==33
analysis=json.loads((work/'dependencies.json').read_text())
assert analysis['all_ports_resolved']
bits=json.loads((work/'trace-bit-dependencies.json').read_text())
paths=[]
for output in analysis['outputs']:
    assert not output['blockers']
    ranges=bits['ranges'] if output['port']=='trace_o' else [dict(lsb=0,width=output['width'],inputs=output['inputs'])]
    paths.append(dict(port=output['port'],ranges=[dict(lo=row['lsb'],width=row['width'],inputs=row['inputs']) for row in ranges]))
record=dict(schema=1,modules=[dict(defname='CVA6CoreBlackbox',source_sha256=sha(source),ports=ports,parameters=parameters,outputs=paths)],
    provenance=dict(experimental=True,trusted_for_production=False,
        scope='Exploratory contract for configured original CVA6. Static graph and small semantic checks pass; actual RTL sensitivity, native source behavior, clock/reset behavior and broad integration remain pending. This file does not establish native CVA6 support.',
        sha256={str(p):sha(p) for p in [fir,source,work/'dependencies.py',work/'normalize_json.py',work/'dependencies.json',work/'trace-bit-dependencies.json',work/'semantics/verification.json',work/'normalized.xml.json']}))
(work/'experimental-contract.json').write_text(json.dumps(record,indent=2)+'\n')
print('experimental source-bound contract:',len(paths),'outputs')
