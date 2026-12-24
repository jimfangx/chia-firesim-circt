from pathlib import Path
import datetime,hashlib,json,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';build=json.loads((w/'reference-scalac.json').read_text());assert build['returncode']==0
java=build['command'][0];cp=build['runtime_classpath'];results=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def compare(label,bits,ids,banks,sources,production=None):
 out=w/'allocation-cases'/label;out.mkdir(parents=True,exist_ok=True)
 reg=out/'registration.tsv';src=out/'sources.tsv'
 reg.write_text(''.join(f'{name}\t{words}\n' for name,words in banks));src.write_text(''.join(f'{name}\t{depth}\n' for name,depth in sources))
 native_cmd=[str(w/'allocation-probe'),str(bits),str(reg),str(src)];native=subprocess.run(native_cmd,capture_output=True,text=True);assert native.returncode==0,native.stderr
 (out/'native.json').write_text(native.stdout);n=json.loads(native.stdout)
 cmd=[java,'-Xmx3G','-cp',cp,'GenerateFPGAManagedControlReference',str(out),str(bits),str(ids),str(reg),str(src)]
 with (out/'generation.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 log=(out/'generation.log').read_text();assert (p.returncode==0)==n['accepted'],(label,p.returncode,n,log[-2500:])
 if n['accepted']:
  matches=re.findall(r'\[\s*([0-9a-f]+),\s*([0-9a-f]+)\]:\s*(\w+)',log)
  source_regions=[dict(name=name,start=int(start,16),size=int(end,16)-int(start,16)+1) for start,end,name in matches]
  assert source_regions==n['regions'],(label,source_regions,n['regions'])
  if sources:assert f'ENGINE_WORDS={7*len(sources)}' in log
  if production:assert production['regions']==source_regions
 else:
  assert n['atomicRejection'] and 'Widgets have allocated' in log,(label,log[-2500:])
 row=dict(label=label,passed=True,address_bits=bits,id_bits=ids,sources=len(sources),widgets=len(banks)+bool(sources),accepted=n['accepted'],native_command=native_cmd,source_command=cmd,source_returncode=p.returncode,regions=n['regions'],evidence_sha256={str(p):sha(p) for p in [reg,src,out/'native.json',out/'generation.log']})
 (out/'result.json').write_text(json.dumps(row,indent=2)+'\n');results.append(row);print(label,'accepted' if n['accepted'] else 'capacity rejected',flush=True)

base=[('SimulationMaster_0',3),('ClockBridgeModule_0',6)]
compare('empty-engine',12,1,base,[])
compare('one-source-size-tie',12,1,base+[('PrintBridgeModule_0',6)],[('source0',65)])
compare('three-source-order',12,1,[('SimulationMaster_0',3),('PrintBridgeModule_0',6),('ClockBridgeModule_0',6),('TracerVBridgeModule_0',15)],[('source2',257),('source0',65),('source1',128)])
for n,bits in [(17,12),(32,12),(64,12),(64,13)]:
 compare(f'{n}-sources-{bits}-bits',bits,1,base+[(f'TracerVBridgeModule_{i}',15) for i in range(n)],[(f'trace{i}',6144) for i in range(n)])
if (w/'production.json').exists():
 production=json.loads((w/'production.json').read_text());assert production['passed']
 banks=[(x['name'],x['registerCount']) for x in production['widgets'] if x['name']!='FPGAManagedStreamEngine_0']
 sources=[(name,int(depth)) for name,depth in (line.split('\t') for line in (w/'production.sources.tsv').read_text().splitlines())]
 compare('production-rocket-print',25,12,banks,sources,production)
proof=dict(passed=True,scope='Native stable region allocation compared with actual Scala Widget.memRegionSize/HasWidgets interconnect elaboration and real FPGAManagedStreamEngine register counts. Register-only non-stream widgets use native-bank-validated word counts; this does not prove their runtime behavior or global dispatch wiring.',cases=results,source_binding_sha256=sha(w/'reference-scalac.json'),native_binding_sha256=sha(w/'allocation-build.json'),producer_sha256=sha(__file__),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'allocation-verification.json').write_text(json.dumps(proof,indent=2)+'\n')
