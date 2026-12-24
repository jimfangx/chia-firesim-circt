from pathlib import Path
import hashlib,json,os,re,subprocess,sys

root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent/'production-timing'
out.mkdir(exist_ok=False)
sys.path.insert(0,str(root/'sims/firesim/sim/goldengate-circt/test/Transforms'))
from FASEDRankStateTrackerDifferential import closure
digest=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
production=out.parent/'native-rocc-f2/FireSim-generated.sv';text=production.read_text()
header=text[:re.search(r'^module\b',text,re.M).start()]
reference=out.parent/'rocc-core-rtl/verification.json';proof=json.loads(reference.read_text());assert proof['passed']
tool=root/'.conda-env/bin/verilator';env=dict(os.environ);env['PATH']=str(tool.parent)+':'+env.get('PATH','')
record={'passed':False,'production_sha256':digest(production),'source_core_comparison_receipt_sha256':digest(reference),
 'scope':'Actual full RoCC F2 emitted timing-model modules and their exact dependency closures compared with original Scala timing RTL. No hardware expressions, declarations or attributes normalized. Reuses the accepted-request scoreboard and traffic from the exact-interface source checks; this is a production replay, not additional matrix cells.',
 'cases':[]}
for case,name in [('a32-p32-llc1','GGFASEDLatencyPipeTimingModel32LLC'),('a31-p20-llc1','GGFASEDLatencyPipeTimingModel20LLC_1')]:
 base=out.parent/'rocc-core-rtl'/case;folder=out/case;folder.mkdir()
 assert any(c['case']==case and c['returncode']==0 for c in proof['runs'])
 body,names=closure(text,name);native=folder/'production.sv';native.write_text(header+body)
 oldname=name.removesuffix('_1');bench=(base/'tb.sv').read_text();old=oldname+' nativeDUT(';assert bench.count(old)==1
 bench=bench.replace(old,name+' nativeDUT(');tb=folder/'tb.sv';tb.write_text(bench)
 source=base/'source.v'
 cmd=[str(tool),'--binary','--timing','--assert','-Wno-fatal','--top-module','tb','--Mdir',str(folder/'obj'),'-j','2',str(tb),str(native),str(source)]
 with (folder/'build.log').open('w')as log:run=subprocess.run(cmd,cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 assert run.returncode==0,(folder/'build.log').read_text()[-5000:]
 run=subprocess.run([str(folder/'obj/Vtb')],env=env,capture_output=True,text=True);(folder/'run.log').write_text(run.stdout+run.stderr)
 assert run.returncode==0,run.stdout+run.stderr
 coverage={n:int(v,16 if n in ['phases','states'] else 10)for n,v in re.findall(r'(\w+)=([0-9a-f]+)',run.stdout.splitlines()[0])}
 expected=next(c['coverage']for c in proof['runs']if c['case']==case)
 assert coverage==expected,(case,coverage,expected)
 record['cases'].append({'case':case,'production_module':name,'dependency_modules':names,'commands':[cmd,[str(folder/'obj/Vtb')]],
  'coverage':coverage,'coverage_matches_isolated_source_comparison':True,
  'input_sha256':{str(p):digest(p)for p in[production,reference,base/'tb.sv',tb,native,source]}})
 (out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
 print('Actual production timing/source comparison',case,coverage['cycles'],'cycles passed',flush=True)
record['passed']=True;(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
