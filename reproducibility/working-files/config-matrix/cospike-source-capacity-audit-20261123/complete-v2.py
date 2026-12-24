from pathlib import Path
import json,hashlib,subprocess
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent
load=lambda p:json.loads(Path(p).read_text())
def D(p):
 h=hashlib.sha256()
 with Path(p).open('rb') as f:
  for b in iter(lambda:f.read(4*1024*1024),b''):h.update(b)
 return h.hexdigest()
first=out/'verification.json';record=load(first);assert record['status']=='running_current_source_Cospike_capacity_reference'
assert all(D(p)==h for p,h in record['input_sha256'].items())
original=out/'oracle.json';cospike=load(original);assert [c['passed'] for c in cospike]==[False,False,True,True,True,True]
assert cospike[2]['total_bytes']==cospike[3]['total_bytes']==1<<34
sourceparent=base/'radiance-nitefury-capacity-current-source-v2-20261123/verification.json';prior=load(sourceparent);assert prior['source_and_native_rejections_agree']
radiance=base/'radiance-nitefury-capacity-current-source-v2-20261123/oracle.json';assert prior['input_sha256'][str(radiance)]==D(radiance)
combined=out/'combined-native-oracle.json';combined.write_text(json.dumps(load(radiance)+cospike,indent=2)+'\n')
# The existing executable's extra malformed-metadata cases intentionally use
# the second Radiance fixture, including its32-bit address bound. Retain that
# tested fixture, then append all six actual source-generated Cospike cases.
source=root/'sims/firesim/sim/goldengate-circt/test/Transforms/HostMemoryAllocationTest.cpp';test=root/'.local/goldengate-circt-tests/goldengate-host-memory-allocation-test'
r=subprocess.run([str(test),str(combined)],cwd=root,capture_output=True,text=True);(out/'native-allocation-test-v2.log').write_text(r.stdout+r.stderr);assert r.returncode==0,r.stderr
parameters={}
for line in (out/'platform-parameters.log').read_text().splitlines():
 if line.startswith('PLATFORM_MEMORY '):
  _,name,size,channels,total=line.split();parameters[name]=dict(bytes_per_channel=int(size),channels=int(channels),total_bytes=int(total))
assert parameters['nitefury']['total_bytes']==1<<30 and parameters['vcu118']['total_bytes']==1<<32 and parameters['f2']['total_bytes']==1<<36
for n,capacity in [(0,1<<30),(1,1<<32)]:assert f'Total requested DRAM of 17179869184B, exceeds host capacity of {capacity}B' in cospike[n]['error']
pins=dict(record['input_sha256'])
for p in [Path(__file__),first,sourceparent,radiance,original,combined,source,test,out/'native-allocation-test-v2.log',out/'scalac.log',out/'platform-parameters.log',out/'reference.log']:pins[str(p)]=D(p)
record.update(status='passed_current_source_original_Cospike_Nitefury_VCU118_capacity_rejections_and_boundary_controls',input_sha256=pins,decision='source_platform_capacity_incompatible',unchanged_target_requested_bytes=1<<34,original_platform_parameters=parameters,original_source_oracle=cospike,source_and_native_rejections_agree=True,native_allocator_test_returncode=0,native_test_oracle=str(combined),native_test_cases=10,initial_native_helper_failure='Original six source cases agreed. Extra malformed-metadata tests assumed the preexisting second Radiance32-bit fixture; a new combined oracle preserves that original fixture and appends all six unmodified Cospike source oracle cases. Initial failure retained; no production allocator changed.')
assert all(D(p)==h for p,h in pins.items())
(out/'verification-v2.json').write_text(json.dumps(record,indent=2)+'\n');print(record['status'],flush=True)
