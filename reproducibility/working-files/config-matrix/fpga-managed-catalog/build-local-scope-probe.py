from pathlib import Path
import hashlib,json,shlex,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-catalog';b=r/'.local/goldengate-circt-tests';p=subprocess.run(['/opt/Xilinx/2025.2/Vitis/bin/ninja','-C',str(b),'-t','commands','goldengate-print-binding-test'],capture_output=True,text=True,check=True);lines=p.stdout.splitlines();old='CMakeFiles/goldengate-print-binding-test.dir/test/Transforms/PrintBridgeBindingTest.cpp.o';obj=str(w/'local-scope-probe.o');binary=str(w/'local-scope-probe')
compile=shlex.split(next(line for line in lines if ' -c ' in line and line.endswith('/PrintBridgeBindingTest.cpp')));compile=[str(w/'local-scope-probe.cpp') if x.endswith('/test/Transforms/PrintBridgeBindingTest.cpp') else obj if x==old else obj+'.d' if x==old+'.d' else x for x in compile]
link=shlex.split(lines[-1]);start=next(i for i,x in enumerate(link) if x.endswith('/c++'));link=link[start:];link=link[:link.index('&&')] if '&&' in link else link
link=[obj if x==old else x for x in link];link[link.index('-o')+1]=binary
for name,cmd in [('compile',compile),('link',link)]:
 with (w/('local-scope-'+name+'.log')).open('w') as log:p=subprocess.run(cmd,cwd=b,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(name,p.returncode)
proof=dict(commands=[compile,link],source_sha256=hashlib.sha256((w/'local-scope-probe.cpp').read_bytes()).hexdigest(),binary_sha256=hashlib.sha256(Path(binary).read_bytes()).hexdigest(),native_build_receipt_sha256=hashlib.sha256((w/'build-status.json').read_bytes()).hexdigest(),scope='Independent verification executable links the same compiled catalog/engine/fabric objects; local-scope, assume-verified module fingerprints replace repeated global-scope printing. Existing verification job/source/executable remain untouched.');(w/'local-scope-build.json').write_text(json.dumps(proof,indent=2)+'\n');print('local-scope verifier built',flush=True)
