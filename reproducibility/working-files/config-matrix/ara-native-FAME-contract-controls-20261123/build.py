from pathlib import Path
import subprocess,shlex,json,hashlib,datetime
root=Path.cwd();out=Path(__file__).resolve().parent;build=root/'.local/goldengate-circt-tests';ninja='/opt/Xilinx/2025.2/Vitis/bin/ninja'
commands=subprocess.check_output([ninja,'-t','commands','goldengate-circt'],cwd=build,text=True).splitlines()
compile=shlex.split(next(x for x in commands if ' -c ' in x and '/tools/goldengate.cpp' in x))
compile[compile.index('-c')+1]=str(out/'emit-fame-catalogue-probe.cpp');compile[compile.index('-o')+1]=str(out/'emit-fame-catalogue-probe.o')
if '-MF' in compile:compile[compile.index('-MF')+1]=str(out/'emit-fame-catalogue-probe.o.d')
if '-MT' in compile:compile[compile.index('-MT')+1]=str(out/'emit-fame-catalogue-probe.o')
link=shlex.split(commands[-1]);link=link[2:-2];link=[x for x in link if not x.startswith('-Wl,--dependency-file=')];link=[str(out/'emit-fame-catalogue-probe.o') if x=='CMakeFiles/goldengate-circt.dir/tools/goldengate.cpp.o' else x for x in link];link[link.index('-o')+1]=str(out/'emit-fame-catalogue-probe')
with (out/'catalogue-probe-build.log').open('w') as log:
 for cmd in ([compile] if not (out/'emit-fame-catalogue-probe.o').exists() else [])+[link]:subprocess.run(cmd,cwd=build,stdout=log,stderr=subprocess.STDOUT,check=True)
record=dict(commands=[compile,link],completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),source_sha256=hashlib.sha256((out/'emit-fame-catalogue-probe.cpp').read_bytes()).hexdigest(),binary_sha256=hashlib.sha256((out/'emit-fame-catalogue-probe').read_bytes()).hexdigest())
(out/'catalogue-probe-build.json').write_text(json.dumps(record,indent=2)+'\n');print('probe built',record['binary_sha256'])
