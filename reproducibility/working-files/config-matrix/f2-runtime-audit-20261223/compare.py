from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json,subprocess,hashlib,shutil,time
D=Path(__file__).resolve().parent
root=D.parents[2]
compiler=root/'.local/goldengate-circt-tests/goldengate-circt'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(item):
 t,entry=item
 m=json.loads(Path(entry['manifest']).read_text())
 argv=m['command']['argv'][:]
 old=Path(argv[5])
 new=D/t
 new.mkdir(exist_ok=False)
 hashes={f['path']:f['sha256'] for f in m['provenance']['golden']['files']}
 for i in (1,3):assert sha(Path(argv[i]))==hashes[argv[i]]
 argv[0]=str(compiler)
 argv[5]=str(new)
 cwd=Path(m['command']['cwd'])
 start=time.time()
 with (D/(t+'.log')).open('w') as f:
  rc=subprocess.run(argv,cwd=cwd,stdout=f,stderr=subprocess.STDOUT,timeout=1200).returncode
 r=dict(target=t,command=argv,reference=entry['manifest'],compiler=sha(compiler),returncode=rc,seconds=time.time()-start)
 if rc==0:
  sv=new/'FireSim-generated.sv'
  listing=new/'firrtl_black_box_resource_files.f'
  if listing.exists():
   with sv.open('ab') as f:
    for line in listing.read_text().splitlines():
     if line.strip():
      with (cwd/line.strip()).open('rb') as res:shutil.copyfileobj(res,f)
      f.write(b'\n')
  match={}
  for name,s in m['circt_inventory'].items():
   if not name.startswith('FireSim-generated.'):continue
   assert sha(old/name)==s['sha256']
   match[name]=sha(new/name)==s['sha256'] if (new/name).exists() else None
  r.update(matches=match,current_rtl=sha(sv))
 (D/(t+'.json')).write_text(json.dumps(r,indent=2))
 print(t,rc,r.get('matches'),flush=True)
targets=json.loads(Path('/scratch/jfx/f2-circt-candidates/generation-result.json').read_text())['targets']
with ThreadPoolExecutor(4) as pool:list(pool.map(check,sorted(targets.items(),key=lambda kv:kv[0]!='rocket')))
