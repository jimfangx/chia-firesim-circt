from pathlib import Path
import json,subprocess,shlex,sys
ROOT=Path('/scratch/jfx/fsim-circt');w=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
proof={'compiler_sha256':json.loads((w/'compiler.json').read_text())['sha256'],'cases':[]}
for p in (ROOT/'.local/config-matrix/vitis-multi-fased-profiles-current-20261120').glob('rows/*/result.json'):
 row=json.loads(p.read_text())
 if row['status']=='compiled':
  row['target']=row['target']+'__'+row['settings']['memory'];proof['cases'].append(row)
assert len(proof['cases'])==3
old_path=w/'profile-sdk-verification.json';old=json.loads(old_path.read_text())if old_path.exists()else {};cached={x['target']:x for x in old.get('cases',[])if old.get('compiler_sha256')==proof['compiler_sha256']}
records=[]
for row in proof['cases']:
 if row['returncode']!=0:continue
 cmd=row['command'];directory=Path(cmd[cmd.index('--output-dir')+1]);products,error=matrix.complete_files(directory,'vitis');assert not error
 prior=cached.get(row['target'])
 if prior and prior['products']==products and all(matrix.digest(n)==h for n,h in prior['runtime_header_sha256'].items()) and matrix.digest(prior['command'][-1])==prior['source_sha256']:
  records.append(prior);print('SDK existing verified case preserved',row['target'],flush=True);continue
 source=w/(row['target'].split('.')[-1]+'-sdk.cpp');source.write_text((w/'sdk-program.txt').read_text());dep=source.with_suffix('.d')
 command=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(directory),'-I'+str(ROOT/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(ROOT/'generators/firechip/bridgestubs/src/main/cc'),'-I'+str(ROOT/'.conda-env/include'),str(source)]
 p=subprocess.run(command,capture_output=True,text=True);source.with_suffix('.log').write_text(p.stdout+p.stderr);assert p.returncode==0,p.stderr[-3000:]
 deps=dep.read_text().replace('\\\n',' ');headers={str(Path(n).resolve()):matrix.digest(n)for n in shlex.split(deps.split(':',1)[1])}
 records.append({'target':row['target'],'command':command,'returncode':0,'products':products,'runtime_header_sha256':headers,'source_sha256':matrix.digest(source)})
 matrix.write_json(w/'profile-sdk-verification.json',{'passed':True,'compiler_sha256':proof['compiler_sha256'],'scope':'Completed successful target replays only; not a whole-matrix result.','cases':records})
 print('Vitis multi-memory SDK',row['target'],'pass',flush=True)

matrix.write_json(w/'profile-sdk-verification.json',{'passed':True,'compiler_sha256':proof['compiler_sha256'],'scope':'Completed successful target replays only; not a whole-matrix result.','cases':records})
