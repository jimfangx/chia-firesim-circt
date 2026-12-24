from pathlib import Path
import datetime,hashlib,json,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';build=json.loads((w/'reference-scalac.json').read_text());production=json.loads((w/'production.json').read_text());assert build['returncode']==0 and production['passed']
out=w/'allocation-cases/production-rocket-print';out.mkdir(parents=True,exist_ok=True)
reg=w/'production.registration.tsv';src=w/'production.sources.tsv'
cmd=[build['command'][0],'-Xmx3G','-cp',build['runtime_classpath'],'GenerateFPGAManagedControlReference',str(out),'25','12',str(reg),str(src)]
with (out/'generation.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(out/'generation.log').read_text()[-2500:]
log=(out/'generation.log').read_text();matches=re.findall(r'\[\s*([0-9a-f]+),\s*([0-9a-f]+)\]:\s*(\w+)',log)
regions=[dict(name=name,start=int(start,16),size=int(end,16)-int(start,16)+1) for start,end,name in matches]
assert regions==production['regions'],(regions,production['regions']);assert f"ENGINE_WORDS={7*production['sources']}" in log
proof=dict(passed=True,scope='Original HasWidgets complete allocation and real FPGA engine header for independently source-ordered native production banks. This does not attach the banks to global dispatch.',command=cmd,returncode=p.returncode,widgets=len(regions),sources=production['sources'],regions=regions,evidence_sha256={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in [reg,src,w/'production.json',out/'generation.log',out/'source-engine.const.h',Path(__file__)]},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(out/'result.json').write_text(json.dumps(proof,indent=2)+'\n');print('production original map agrees',len(regions),'widgets',production['sources'],'sources',flush=True)
