from pathlib import Path
import json,re,hashlib,subprocess,concurrent.futures
r=Path.cwd();w=r/'.local/config-matrix/tracerv-widths';record=json.loads((w/'production-verification.json').read_text());known=set()
for folder in ['production-ibex','production-mixed-0','production-mixed-1','production-mixed-2']:
 for row in json.loads((w/folder/'verification.json').read_text())['rows']:
  paths=row['sources'];es=next(Path(f) for f in paths if f.endswith('GGTracerVTokenEngine.sv'));bs=next(Path(f) for f in paths if f.endswith('GGTracerVTriggerConfig.sv'));known.add((es.read_bytes(),bs.read_bytes()))
jobs=[]
for row in record['rows']:
 if row['status']!='compiled':continue
 p=Path(row['receipt']);sv=p.parent/'candidate/FireSim-generated.sv';s=sv.read_text()
 for ordinal,c in enumerate(row['components']):
  suffix='_'+str(ordinal) if ordinal else '';bodies=[]
  for name in ['GGTracerVTokenEngine','GGTracerVTriggerConfig']:
   b=re.search(r'(?ms)^module '+name+suffix+r'\b.*?^endmodule',s)[0];bodies.append((re.sub(r'\b'+name+suffix+r'\b',name,b)+'\n').encode())
  pair=tuple(bodies)
  if pair in known:continue
  known.add(pair);key=c['key'];params=[key[n] for n in ['retireWidth','iaddrWidth','insnWidth','causeWidth','tvalWidth']]+[key.get('wdataWidth') or 0];case='tracer-'+'-'.join(map(str,params));i=len(jobs);dest=w/f'production-feature-{i}';cmd=['python3',str(r/'sims/firesim/sim/goldengate-circt/test/Transforms/TracerVRTLTest.py'),'--production-sv',str(sv),'--engine-ordinal',str(ordinal),'--case',case,'--verilator',str(r/'.conda-env/bin/verilator'),'--reference-dir',str(r/'sims/firesim/sim/goldengate-circt/test/Transforms/Inputs/TracerV'),'--output-dir',str(dest)];jobs.append({'receipt':str(p),'ordinal':ordinal,'parameters':params,'folder':str(dest),'command':cmd})
(w/'production-features-source.json').write_text(json.dumps(jobs,indent=2)+'\n');print('Additional exact component variants:',len(jobs),flush=True)
def execute(job):
 p=subprocess.run(job['command'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);Path(job['folder']+'.log').write_text(p.stdout);print(p.stdout[-1000:],flush=True);assert p.returncode==0,p.stdout[-3000:]
with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:list(pool.map(execute,jobs))
