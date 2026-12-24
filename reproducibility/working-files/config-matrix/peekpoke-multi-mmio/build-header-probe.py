from pathlib import Path
import json,shlex,subprocess,sys
ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent;build=ROOT/'.local/goldengate-circt-tests'
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
proof=json.loads((work/'build.json').read_text());assert proof['returncode']==0 and proof['sources_unchanged']
commands=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands','goldengate-circt'],cwd=build,text=True).splitlines()
line=next(c for c in commands if 'tools/goldengate.cpp' in c and ' -c ' in c)
compile_cmd=shlex.split(line);old_source=compile_cmd[compile_cmd.index('-c')+1];old_object=compile_cmd[compile_cmd.index('-o')+1]
source=ROOT/'sims/firesim/sim/goldengate-circt/test/Support/PeekPokeMultiPortHeaderProbe.cpp';obj=str(work/'header-probe.o')
compile_cmd=[str(source)if x==old_source else obj if x==old_object else x for x in compile_cmd]
for flag in ['-MF','-MT']:
 if flag in compile_cmd:compile_cmd[compile_cmd.index(flag)+1]=str(work/'header-probe.o.d')if flag=='-MF'else obj
tokens=shlex.split(next(c for c in commands if ' -o goldengate-circt 'in c));link=tokens[tokens.index('/usr/bin/c++'):]
if '&&'in link:link=link[:link.index('&&')]
link[link.index('-o')+1]=str(work/'header-probe');link=[obj if x==old_object else x for x in link if not x.startswith('-Wl,--dependency-file=')]
for label,cmd in [('compile',compile_cmd),('link',link)]:
 with(work/('header-probe-'+label+'.log')).open('w')as log:result=subprocess.run(cmd,cwd=build,stdout=log,stderr=subprocess.STDOUT)
 print('Complete PeekPoke exporter',label,result.returncode,flush=True)
 if result.returncode:print((work/('header-probe-'+label+'.log')).read_text()[-4500:]);raise SystemExit(result.returncode)
print('Header probe build ready',flush=True)
