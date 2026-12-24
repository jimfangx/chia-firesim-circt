from pathlib import Path
import hashlib,json,subprocess
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
build=json.load(open(out/'source-reference/generation.json'));assert build['complete']
old=build['command'];cmd=old[:old.index('-d')]
cp=str(out/'source-reference/classes')+':'+cmd[cmd.index('-classpath')+1];cmd[cmd.index('-classpath')+1]=cp
classes=out/'parameter-classes-v3';classes.mkdir()
source=root/'automation/config_matrix/reference/ControlAddressParameters.scala'
platform_build=json.load(open(root/'.local/config-matrix/platform-scala-integration/verification.json'))
assert platform_build['returncode']==0 and all(sha(p)==h for p,h in platform_build['source_sha256'].items())
platform_classes=platform_build['command'][platform_build['command'].index('-d')+1]
cp=platform_classes+':'+cp;cmd[cmd.index('-classpath')+1]=cp
config_source=root/'sims/firesim/sim/midas/src/main/scala/configs/CompilerConfigs.scala'
cmd+=['-d',str(classes),str(source)]
with (out/'parameters-compile.log').open('w')as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
assert r.returncode==0,(out/'parameters-compile.log').read_text()
platforms=json.load(open(root/'.local/config-matrix/library-rocket-inventory-v2-20261120/inventory.json'))['platforms']
run=[cmd[0],'-Xmx1G','-cp',str(classes)+':'+cp,'ControlAddressParameters']+['firesim.configs.'+n for n in platforms.values()]
r=subprocess.run(run,cwd=root,capture_output=True,text=True);(out/'parameters.log').write_text(r.stdout+r.stderr)
assert r.returncode==0,r.stderr
rows=[json.loads(line)for line in r.stdout.splitlines()if line.startswith('{')];assert len(rows)==30
for row in rows:
 assert row['dataBits']==32 and row['idBits']==(1 if row['platform'].endswith('BaseVitisConfig')else 12)
record={'status':'passed','compile_command':cmd,'command':run,'cases':rows,'source_sha256':sha(source),'compiler_configs_sha256':sha(config_source),'platform_class_sha256':{str(p):sha(p)for p in Path(platform_classes).rglob('*.class')},'source_config_sha256':build['input_sha256'],'scope':'Original compiler platform Configs,10platforms x3 explicit CtrlNastiKey widths. Source data/ID widths retained; target RTL unchanged.'}
(out/'parameters-verification.json').write_text(json.dumps(record,indent=2)+'\n')
print('Original source compiler parameters:30/30 width overrides across10platforms passed',flush=True)
