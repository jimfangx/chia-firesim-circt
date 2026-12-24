from pathlib import Path
import hashlib, json, subprocess

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
build=root/'.local/goldengate-circt-tests'
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
load=lambda p:json.loads(Path(p).read_text())
prior=load(root/'.local/config-matrix/spi-peekpoke-transport-20261122/widget-build.json')
assert prior['status']=='passed' and all(digest(p)==h for p,h in prior['input_sha256'].items())
obj=out/'emitter.o';exe=out/'emit-controller'
compile=prior['compile_command'].copy();compile[compile.index('-c')+1]=str(out/'emit.cpp');compile[compile.index('-o')+1]=str(obj)
for flag in ['-MT','-MF']:
    if flag in compile:compile[compile.index(flag)+1]=str(obj) if flag=='-MT' else str(out/'emitter.d')
link=[str(obj) if x==str(root/'.local/config-matrix/spi-peekpoke-transport-20261122/emitter.o') else x for x in prior['link_command']]
link[link.index('-o')+1]=str(exe)
pins={str(p):digest(p) for p in [out/'emit.cpp',Path(__file__),root/'.local/config-matrix/spi-peekpoke-transport-20261122/widget-build.json']}
for x in link:
    p=Path(x) if Path(x).is_absolute() else build/x
    if x.endswith(('.o','.a','.so')) and p!=obj and p.is_file():pins[str(p.resolve())]=digest(p)
record={'status':'running','input_sha256':pins,'compile_command':compile,'link_command':link,'steps':[],'scope':'Component probe links unchanged fully built compiler objects; invokes the actual production normalizeFAMEInput before the same native model-graph rewrite/RTL emitter. No compiler implementation substitution or canonical source edit.','full_matrix_complete':False}
for label,cmd in [('compile',compile),('link',link)]:
    with (out/(label+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=build,stdout=log,stderr=subprocess.STDOUT)
    record['steps'].append({'name':label,'returncode':r.returncode})
    (out/'emitter-build.json').write_text(json.dumps(record,indent=2)+'\n')
    assert r.returncode==0,(out/(label+'.log')).read_text()[-3000:]
assert all(digest(p)==h for p,h in pins.items())
record.update(status='passed',emitter_sha256=digest(exe))
(out/'emitter-build.json').write_text(json.dumps(record,indent=2)+'\n')
print('Production normalization/FAME controller probe linked to pinned compiler objects',flush=True)
