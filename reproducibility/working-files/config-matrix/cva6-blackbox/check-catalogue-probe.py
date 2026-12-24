from pathlib import Path
import datetime,hashlib,json,subprocess
root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox';tool=work/'emit-fame-catalogue-probe'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
rows=[]
for name,source in [('generic',work/'fame-probe'),('stock',work/'stock/fame-probe')]:
 out=work/'catalogue-probe'/name;out.mkdir(parents=True,exist_ok=True)
 cmd=[str(tool),str(source/'probe.fir'),str(source/'probe.anno.json'),str(out/'native')]
 with (out/'emit.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 assert r.returncode==0,(out/'emit.log').read_text();assert (out/'native.sv').read_bytes()==(source/'native.sv').read_bytes()
 rows.append(dict(name=name,command=cmd,source_sha256=sha(source/'probe.fir'),annotations_sha256=sha(source/'probe.anno.json'),reference_rtl_sha256=sha(source/'native.sv'),automatic_rtl_sha256=sha(out/'native.sv'),same_rtl=True))
source=work/'fame-probe';original=(source/'probe.fir').read_text();annotations=json.loads((source/'probe.anno.json').read_text());oldpath=next(p['path'] for p in annotations if p['class']=='firrtl.transforms.BlackBoxPathAnno');negatives=[]
for kind in ['source','parameters']:
 out=work/'catalogue-probe'/('rejected-'+kind);out.mkdir(parents=True,exist_ok=True);fir=original;anno=json.loads(json.dumps(annotations))
 if kind=='source':
  fake=out/'CVA6CoreBlackbox.preprocessed.sv';fake.write_bytes(Path(oldpath).read_bytes()+b'\n// stale source\n')
  for entry in anno:
   if entry.get('path')==oldpath:entry['path']=str(fake)
 else:
  text='    parameter BHT_ENTRIES = 16';assert fir.count(text)==1;fir=fir.replace(text,'    parameter BHT_ENTRIES = 32')
 (out/'probe.fir').write_text(fir);(out/'probe.anno.json').write_text(json.dumps(anno,indent=2)+'\n');cmd=[str(tool),str(out/'probe.fir'),str(out/'probe.anno.json'),str(out/'native')]
 with (out/'emit.log').open('w') as log:r=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
 text=(out/'emit.log').read_text();assert r.returncode!=0 and 'unresolved combinational dependencies' in text and 'CVA6CoreBlackbox' in text,text;assert not (out/'native.sv').exists();negatives.append(dict(kind=kind,command=cmd,returncode=r.returncode,log_sha256=sha(out/'emit.log')))
record=dict(passed=True,rows=rows,negatives=negatives,tool_sha256=sha(tool),producer_sha256=sha(Path(__file__)),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),scope='Actual native FAME graph API: automatic catalogue output is byte-identical to explicit contracts for generic and stock parameterizations. Stale source and unlisted parameter values remain unresolved and emit no RTL. Compiler main build is separate.')
(work/'catalogue-probe-verification.json').write_text(json.dumps(record,indent=2)+'\n');print('PASS automatic catalogue API:2 exact RTL matches,2 conservative rejections')
