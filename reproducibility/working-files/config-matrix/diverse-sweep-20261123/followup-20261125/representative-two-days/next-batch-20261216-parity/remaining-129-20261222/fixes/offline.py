from pathlib import Path
import sys,os,subprocess,shutil,re,json
D=Path(__file__).resolve().parent/'vex-build'
D.mkdir(exist_ok=True)
root=Path('/scratch/jfx/fsim-circt')
v=root/'generators/vexiiriscv/VexiiRiscv'
s=v/'ext/SpinalHDL'
java=root/'.conda-env/lib/jvm/bin'
jars={f.name:f for f in Path('/home/ubuntu/.cache/coursier').rglob('*.jar')}
names=['scala-'+n+'-2.13.16.jar' for n in ('library','compiler','reflect')]+['scopt_2.13-4.1.0.jar','commons-io-2.15.0.jar','scalactic_2.13-3.2.17.jar','scala-xml_2.13-2.2.0.jar','slf4j-api-1.7.36.jar','scala-parallel-collections_2.13-1.0.4.jar']
cp=[jars[n] for n in names]
def run(a,name):
 print(name,flush=True)
 (D/(name+'.json')).write_text(json.dumps(list(map(str,a)),indent=2))
 with open(D/(name+'.log'),'w') as f:
  result=subprocess.run(a,stdout=f,stderr=subprocess.STDOUT,cwd=D)
 if result.returncode:sys.exit(result.returncode)
for name in ['idslpayload','idslplugin','sim','core','lib','vex']:
 out=D/name
 out.mkdir(exist_ok=True)
 plugin=D/'idslplugin.jar'
 if (D/(name+'.done')).exists():
  cp.append(out)
  continue
 base=(v if name=='vex' else s/name)/'src/main'
 src=[]
 for p in sorted(base.rglob('*.scala')):
  if p.name=='Affinity.scala':continue
  if name=='vex' and (any(x in p.relative_to(base).parts for x in ('test','tester','demo','sandbox','litex')) or p.name in ['Elf.scala','SimdAddPlugin.scala','SimdAddRawPlugin.scala']) and p.name!='WhiteboxerPlugin.scala':continue
  st=p.read_text().replace('FlowArbiter(inputs, output)','FlowArbiter(inputs.toSeq, output)').replace(' unbounded()', '.unbounded()').replace(' unbounded ()', '.unbounded()')
  if name in ['core','sim','lib']:
   st=re.sub(r'(?m)^ *(?:import net.openhft.affinity.*|val initialAffinity = Affinity.getAffinity|spinal.affinity.Affinity\(.*)$','',st)
   st=st.replace('val systemInfo = new oshi.SystemInfo','').replace('systemInfo.getHardware.getProcessor.getLogicalProcessorCount','Runtime.getRuntime.availableProcessors()').replace('new oshi.SystemInfo().getHardware.getProcessor.getLogicalProcessorCount','Runtime.getRuntime.availableProcessors()')
  if name=='vex':
   from port import adapt
   st=adapt(p,st)
  if p.name=='TilelinkVexiiRiscvFiber.scala':
   st=re.sub('(?m)^import net.fornwall.jelf.*$','',st).replace('ClintPort, Elf,','ClintPort,')
  if st!=p.read_text():
   p=D/'src'/name/p.relative_to(base)
   p.parent.mkdir(exist_ok=True,parents=True)
   p.write_text(st)
  src.append(p)
 if name=='core':
  h=subprocess.check_output(['git','rev-parse','HEAD'],cwd=s,text=True).strip()
  p=D/'Info.scala'
  p.write_text('package spinal.core\nobject Info { val version="dev"; val name="SpinalHDL-core"; val gitHash="'+h+'" }')
  src.append(p)
 paths=os.pathsep.join(map(str,cp+[out]))
 j=list(base.rglob('*.java'))
 opts=['-Xplugin:'+str(plugin),'-Xplugin-require:idsl-plugin'] if name in ['core','lib','vex'] else []
 run([java/'java','-XX:ActiveProcessorCount=6','-Xmx5g','-cp',paths,'scala.tools.nsc.Main','-classpath',paths,'-language:reflectiveCalls','-d',out]+opts+src+j,name)
 if j:run([java/'javac','-classpath',paths,'-d',out]+j,name+'-java')
 if name=='idslplugin':
  shutil.copy2(base/'resources/scalac-plugin.xml',out)
  run([java/'jar','cf',plugin,'-C',out,'.'],name+'-jar')
 cp.append(out)
 (D/(name+'.done')).touch()
(D/'classpath').write_text(os.pathsep.join(map(str,cp)))
