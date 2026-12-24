from pathlib import Path
import hashlib,json
root=Path.cwd();work=root/'.local/config-matrix/multi-fased-mmio'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def load(p):return json.loads(Path(p).read_text())
p=work/'verification.json';v=load(p);extra=load(work/'supplemental-source-verification.json')
for n,h in extra['implementation'].items():assert sha(root/n)==h,n
v['automation_implementation_sha256']=extra['implementation']
v['source_rtl_control_response_comparison']=extra['source_rtl_control_contract']
for name in ['fir-archive-verification.json','fir-archive-roundtrip.json','fir-archive-unit.log','supplemental-source-verification.json']:
 q=work/name
 if name.endswith('verification.json') and name.startswith('fir-archive'):assert load(q)['passed']
 v['evidence'][name]={'path':str(q),'sha256':sha(q)}
a=load(work/'fir-archive-verification.json');assert sha(a['journal'])==a['journal_sha256']
v['fir_archive_restore_command']=a['restoration']
v['fir_archive_reclaimed_bytes']=a['summary']['estimated_reclaimed_bytes']
p.write_text(json.dumps(v,indent=2)+'\n')
print('Supplemental archive and source-contract evidence bound to milestone verification.')
