from retry import *
import shlex
build=LOCAL.parent/'goldengate-circt-tests'
commands=[]
def run_cmd(args):
 commands.append(args)
 write(D/'build-commands.json',commands)
 subprocess.run(args,cwd=build,check=True)
def compile_obj(cmd,name):
 args=shlex.split(cmd)
 fn=args[args.index('-o')+1]
 run_cmd([x.replace(fn,str(D/name)) for x in args])
 return fn
for target in ['goldengate-circt','goldengate-external-dependency-test']:
 lines=subprocess.check_output(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-t','commands',target],cwd=build,text=True).splitlines()
 link=shlex.split(lines[-1])[2:-2]
 for f in ['ExternalModuleDependencies.cpp','ExternalModuleDependenciesTest.cpp']:
  objs=[x for x in lines if x.endswith('/'+f)]
  if not objs:continue
  name=f+'.o'
  if f=='ExternalModuleDependencies.cpp' and target!='goldengate-circt':oldname=shlex.split(objs[0])[-3]
  else:oldname=compile_obj(objs[0],name)
  link[link.index(oldname)]=str(D/name)
 link[link.index('-o')+1]=str(D/target)
 run_cmd([a for a in link if not a.startswith('-Wl,--dependency-file=')])
 if target.endswith('test'):
  run_cmd([str(D/target),str(D/'external-dependency')])
