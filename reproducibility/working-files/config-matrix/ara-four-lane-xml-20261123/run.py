from pathlib import Path
import json,hashlib,subprocess,re,resource,collections
root=Path('/scratch/jfx/fsim-circt');base=root/'.local/config-matrix';out=Path(__file__).resolve().parent;load=lambda p:json.loads(Path(p).read_text());D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();inputs=base/'current-source-remaining-baseline-20261120/inputs';configs={};pins={str(Path(__file__)):D(Path(__file__))}
for f in inputs.glob('*/result.json'):
 j=load(f)
 if j.get('target') not in ['chipyard.V8192Ara4LaneRocketConfig','chipyard.V8192Ara4LaneShuttleConfig']:continue
 assert j['status']=='elaborated';fir=f.parent/'FireSim.fir';assert D(fir)==j['products']['FireSim.fir'];lines=[];active=False
 with fir.open() as stream:
  for line in stream:
   if re.match(r'^  extmodule AraBlackbox(?:\s|:)',line):active=True
   elif active and re.match(r'^  (?:module|extmodule)\s',line):break
   if active:lines.append(line)
 params={m[1]:m[2] for line in lines if (m:=re.match(r'^    parameter (\w+) = (\d+)$',line.rstrip()))};assert len(params)==7;configs[j['target']]=params;pins[str(f)]=D(f);pins[str(fir)]=D(fir)
assert len(configs)==2 and len({json.dumps(p,sort_keys=True) for p in configs.values()})==1;params=next(iter(configs.values()));assert params['NLANES']=='4' and params['VLEN']=='8192' and params['AXI_DATA_WIDTH']=='128';record=dict(status='running',input_sha256=pins,original_source_configurations=configs,cases=[],scope='Both original named four-lane Ara configs share exact seven external parameters. Elaborate unchanged physical and Verilator source profiles with those parameters. Preserve original128bitAXI,8192bitVLEN,four lanes, gated clocks and RAM definitions; no native compiler/dependency contract/SDK/runtime/FPGA or fullmatrix pass inferred.',full_matrix_complete=False)
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
save();resource.setrlimit(resource.RLIMIT_CORE,(0,0))
for mode,proofname in [('physical','ara-physical-xml-20261123/physical-source-verification.json'),('verilator','ara-source-closure-audit-20261122/xml-original-flags-verification.json')]:
 proof=base/proofname;j=load(proof);assert j['returncode']==0;assert all(D(p)==h for p,h in j['input_sha256'].items());pins[str(proof)]=D(proof);cmd=j['command'][:];cmd=[arg.split('=',1)[0]+'='+params[arg.split('=',1)[0][2:]] if arg.startswith('-G') else arg for arg in cmd];cmd[cmd.index('--Mdir')+1]=str(out/('model-'+mode));xml=out/('AraBlackbox.'+mode+'.xml');cmd[cmd.index('--xml-output')+1]=str(xml);case=dict(source_profile=mode,status='running',command=cmd);record['cases'].append(case);save()
 with (out/(mode+'.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 text=(out/(mode+'.log')).read_text();case.update(status='passed_source_RTL_elaboration' if r.returncode==0 else 'failed_source_RTL_elaboration',returncode=r.returncode,log_sha256=D(out/(mode+'.log')),error_lines=[line for line in text.splitlines() if line.startswith('%Error')],warning_categories=dict(collections.Counter(re.findall(r'%Warning-([A-Z0-9_]+)',text))))
 if r.returncode==0:case['xml_sha256']=D(xml)
 save();print(mode,case['status'],case['error_lines'],flush=True)
record['status']='passed_both_original_four_lane_Ara_source_profiles_RTL_elaboration' if all(c['returncode']==0 for c in record['cases']) else 'failed_four_lane_Ara_source_profile_RTL_elaboration';save();raise SystemExit(0 if record['status'].startswith('passed') else 1)
