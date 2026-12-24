"""Automatic native stream discovery on original frozen production boundaries.

Selected pre-CPU-queue TracerV stages bind to the real engine/fabric while every
original module stays unchanged. The existing CPU queue boundary and altered
constructor/reset/valid/ready wiring must reject without publishing artifacts.
Global control allocation, all bridge drivers, platform CDC and Vitis remain
outside this selected stage check.
"""
from pathlib import Path
import datetime,hashlib,json,os,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-catalog';ref=w/'production-trace-reference';out=w/'production-catalogs';out.mkdir(exist_ok=True);binary=r/'.local/goldengate-circt-tests/goldengate-print-binding-test';rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert json.loads((w/'build-status.json').read_text())['returncode']==0
assert json.loads((w/'ctest-status.json').read_text())['returncode']==0
assert json.loads((w/'production-trace-reference.json').read_text())['returncode']==0
for label in ['token','trigger','control','stream-queue']:
 source=ref/('post-fame-tracerv-'+label+'.mlir');destination=out/label;cmd=[str(binary),'--fpga-bridge-catalog',str(source),str(destination)]
 with (out/(label+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 expected=label!='stream-queue';assert (p.returncode==0)==expected,(label,p.returncode,(out/(label+'.log')).read_text()[-2000:])
 if expected:
  catalog=json.loads(Path(str(destination)+'.catalog.json').read_text());assert catalog==[dict(name='TRACERVBRIDGEMODULE_0_to_cpu_stream',port='tracerv_stream',depth=6144,widthBytes=64)]
 else:
  assert 'raw constructor-matched producer before CPU buffering' in (out/(label+'.log')).read_text();assert not Path(str(destination)+'.mapped.mlir').exists()
 rows.append(dict(label=label,passed=True,accepted=expected,command=cmd,source_sha256=sha(source)))
source=ref/'post-fame-tracerv-token.mlir';text=source.read_text();match=re.search(r'^    firrtl.module @GGTracerVTokenWrapper\(.*?^    }',text,re.M|re.S);assert match;module=match[0];token='!firrtl.bundle<ready flip: uint<1>, valid: uint<1>, bits: uint<512>>'
mutations={}
for label,field in [('valid-override','valid'),('ready-override','ready')]:
 name='%tracerv_stream' if field=='valid' else '%TracerVBridgeModule_0_stream'
 extra='      %catalog_fault_zero = firrtl.constant 0 : !firrtl.uint<1>\n'+f'      %catalog_fault_field = firrtl.subfield {name}[{field}] : {token}\n'+'      firrtl.strictconnect %catalog_fault_field, %catalog_fault_zero : !firrtl.uint<1>\n'
 changed=module[:-5]+extra+'    }';mutations[label]=text[:match.start()]+changed+text[match.end():]
extra='      %catalog_fault_zero = firrtl.constant 0 : !firrtl.uint<1>\n      firrtl.strictconnect %TracerVBridgeModule_0_reset, %catalog_fault_zero : !firrtl.uint<1>\n';mutations['reset-override']=text[:match.start()]+module[:-5]+extra+'    }'+text[match.end():]
changed,n=re.subn(r'(goldengate\.bridgeConstructor = \{[^}]*?iaddrWidth = )\d+',r'\g<1>41',text,count=1);assert n==1;mutations['constructor-mismatch']=changed
for label,mutated in mutations.items():
 candidate=out/(label+'.mlir');candidate.write_text(mutated);destination=out/label;cmd=[str(binary),'--fpga-bridge-catalog',str(candidate),str(destination)]
 with (out/(label+'.log')).open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 message=(out/(label+'.log')).read_text();assert p.returncode!=0 and 'FPGA TracerV source requires its unique raw constructor-matched producer before CPU buffering' in message,(label,p.returncode,message[-3000:]);assert not Path(str(destination)+'.mapped.mlir').exists()
 rows.append(dict(label=label,passed=True,accepted=False,command=cmd,source_sha256=sha(candidate)))
proof=dict(passed=True,scope=__doc__,rows=rows,positive_production_boundaries=3,production_queue_and_fault_rejections=5,native_generator_sha256=sha(binary),evidence_sha256={str(p):sha(p) for p in [source,w/'build-status.json',w/'ctest-status.json',w/'production-trace-reference.json',Path(__file__)]},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'production-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Automatic production catalog verified: 3 raw stages, CPU queue and 4 wiring/constructor rejections',flush=True)
