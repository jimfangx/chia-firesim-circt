from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-fabric';ref=json.loads((w/'reference-scalac.json').read_text());assert ref['current_local_library_sources_compiled'];old=json.loads((r/'.local/config-matrix/fpga-managed-streams/reference-scalac-stable.json').read_text());cp=str(w/'reference-classes-current-source')+':'+str(r/'.local/config-matrix/fpga-managed-streams/reference-classes-stable')+':'+old['command'][old['command'].index('-classpath')+1];rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
for label,p2p,depths in [('normal',False,'65,128,257'),('p2p',True,'3,5,8')]:
 out=w/'full-engine-reference'/label;out.mkdir(parents=True,exist_ok=True);cmd=[old['command'][0],'-Xmx3G','-cp',cp,'GenerateFPGAManagedStreamsReference',str(out),str(p2p).lower(),depths]
 with (out/'generation.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 row=dict(label=label,command=cmd,returncode=p.returncode,engine_source_binding_sha256=sha(r/'.local/config-matrix/fpga-managed-streams/reference-scalac-stable.json'),fabric_source_binding_sha256=sha(w/'current-source-scalac.json'),products={p.name:sha(p) for p in out.iterdir() if p.suffix in ['.v','.fir','.h','.json']});(out/'result.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,p.returncode,flush=True)
(w/'full-engine-reference.json').write_text(json.dumps(dict(passed=all(x['returncode']==0 for x in rows),rows=rows,scope='Complete original stream engine/MMIO with current AXI4Buffer/Xbar/IdIndexer/TLArbiter source class overrides, no transport seams.',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n');assert all(x['returncode']==0 for x in rows)
