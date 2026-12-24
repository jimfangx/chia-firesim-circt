from pathlib import Path
import gzip,hashlib,importlib.util,json,sys,time
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-xbar';test=root/'sims/firesim/sim/goldengate-circt/test/Transforms/MultiFASEDXbarRTLTest.py';sys.path.insert(0,str(test.parent));spec=importlib.util.spec_from_file_location('multi',test);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
while not (w/'rtl-verification.json').exists():time.sleep(2)
raw=json.loads((w/'rtl-verification.json').read_text());assert raw['passed'] and raw['source_case_count']==8 and len(raw['cases'])==16
meta=json.loads((w/'native-test.json').read_text());assert sha(meta['path'])==meta['sha256'];dest=test.parent/'Inputs/MultiFASEDXbar';prov=json.loads((dest/'provenance.json').read_text());oracles={(r['models'],r['channels']):r for r in prov['oracles']};rows=[]
for r in raw['cases']:
 count=r['models'];channels=r['channels'];out=w/'rtl'/f'count{count}-{channels}ch';mode=r['mode'];assert meta['sha256']==r['native_builder_sha256']
 for n,h in r['sha256'].items():assert sha(n)==h,n
 fields=mod.legacy.ports(mod.legacy.module((out/'native.sv').read_text(),'GGHostMemoryCrossbar'));tb=mod.legacy.stress_testbench(fields,channels,0).replace('Ref_HostMemoryXbarReference','Ref_MultiFASEDXbarReference') if mode=='stress' else mod.legal(fields,count,channels);assert tb==(out/(mode+'.tb.sv')).read_text()
 oracle=oracles[count,channels];fixture=dest/oracle['file'];assert sha(fixture)==oracle['sha256'];decompressed=gzip.decompress(fixture.read_bytes());assert hashlib.sha256(decompressed).hexdigest()==oracle['uncompressed_sha256'];assert decompressed==(w/'reference'/f'count{count}-{channels}ch'/'source.sv').read_bytes()
 rows.append({'models':count,'channels':channels,'mode':mode,'testbench_sha256':sha(out/(mode+'.tb.sv')),'fixture_sha256':sha(fixture)})
record={'passed':True,'final_native_builder_sha256':meta['sha256'],'portable_test':str(test),'portable_test_sha256':sha(test),'raw_verification_sha256':sha(w/'rtl-verification.json'),'source_cases':8,'runs':16,'simulation_cycles':raw['simulation_cycles'],'comparison_cycles':raw['comparison_cycles'],'additional_cycles_credited':0,'scope':'Final crossbar fixture binary is identical to every tested producer. The repository test generator reproduces all sixteen tested benches exactly; frozen fixtures decompress to every tested source reference. No additional runs or cycles credited.','rows':rows}
(w/'source-rtl-binding.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='rows'},indent=2))
