from pathlib import Path
import hashlib,json,subprocess,os,struct
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;original=root/'.local/config-matrix/noceval-original-runtime-v2-20261122';orderdir=root/'.local/config-matrix/noceval-original-callback-order-20261122';guard=root/'automation/config_matrix/reference/noceval/ingress_output_defaults.cc';D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text());orders=load(orderdir/'verification.json');assert orders['status']=='passed_original_callback_order_all9';cxx=root/'.conda-env/bin/x86_64-conda-linux-gnu-c++';files=[Path(__file__),out/'capture.cpp',guard,original/'outcomes-all9.json',orderdir/'verification.json'];pins={str(p):D(p) for p in files};record={'status':'running','input_sha256':pins,'steps':[],'cases':[],'scope':'Full original NoC request/response and per-callback stdout traces from unchanged compiled original networks, traffic source and original main. Transparent previous-payload guard already verified against all nine originals. Preserve complete original output and original seven successes/two HDL latency-assert failures. Trace includes partial terminal callback batches rather than inventing missing events. No native FAME or all-nine host runtime claim.','full_matrix_complete':False}
def save():
 assert all(D(p)==h for p,h in pins.items());(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n')
def run(name,cmd,env=None):
 with (out/(name+'.log')).open('w') as log:r=subprocess.run(list(map(str,cmd)),cwd=root,env=env,stdout=log,stderr=subprocess.STDOUT)
 record['steps'].append({'name':name,'command':list(map(str,cmd)),'returncode':r.returncode,'log_sha256':D(out/(name+'.log'))});save();return r.returncode
save();assert run('guard-build',[cxx,'-std=c++17','-O2','-D__wrap_ingress_tick=guard_ingress_tick','-c',guard,'-o',out/'guard.o'])==0;assert run('capture-build',[cxx,'-std=c++17','-O2','-c',out/'capture.cpp','-o',out/'capture.o'])==0
for i in range(9):
 name='EvalTestConfig%02d'%i;directory=original/name;obj=directory/'obj';caseorder=next(c['order'] for c in orders['cases'] if c['target']==name);parts=[obj/n for n in ['test.o','VEvalHarness__ALL.a','TrafficEval.o','verilated.o','verilated_dpi.o','verilated_vpi.o','verilated_threads.o']]+[directory/'netrace.o',out/'guard.o',out/'capture.o'];pins.update({str(p):D(p) for p in parts});binary=out/name;assert run(name+'-build',[cxx,*parts,'-Wl,--wrap=ingress_tick','-Wl,--wrap=egress_tick','-pthread','-latomic','-o',binary])==0;trace=out/(name+'.bin');env=dict(os.environ);env['NOCEVAL_TRACE_FILE']=str(trace);rc=run(name,[binary],env);expected=-6 if i in [3,5] else 0;assert rc==expected,(name,rc);text=(out/(name+'.log')).read_text();assert text==(directory/'original.log').read_text(),name+' trace instrumentation changed original output'
 event_count=0;fatal_events=0;stdout_parts=[];complete_stdout=bytearray();complete_frames=0;frame_text=bytearray();lastcycle=-1;first_success_cycle=None;first_fatal_cycle=None
 with trace.open('rb') as f:
  assert struct.unpack('<II',f.read(8))==(0x4e4f4345,1)
  while raw:=f.read(68):
   assert len(raw)==68;v=struct.unpack('<17I',raw);cycle=v[0]+(v[1]<<32);kind,identity=v[2:4];payload=f.read(v[16]);assert len(payload)==v[16];label=('ingress' if kind==0 else 'egress')+':'+str(identity);assert label==caseorder[event_count%len(caseorder)];assert cycle==event_count//len(caseorder);lastcycle=cycle;frame_text+=payload
   if kind==1:
    if v[11]&2 and first_success_cycle is None:first_success_cycle=cycle
    if v[11]&4:
     fatal_events+=1
     if first_fatal_cycle is None:first_fatal_cycle=cycle
   event_count+=1
   if event_count%len(caseorder)==0:complete_frames+=1;complete_stdout+=frame_text;frame_text.clear()
 assert (fatal_events>0)==(i in [3,5]);stdoutfile=out/(name+'-complete-stdout.txt');stdoutfile.write_bytes(complete_stdout);pins[str(stdoutfile)]=D(stdoutfile)
 case={'target':name,'returncode':rc,'original_full_output_identical':True,'callback_order':caseorder,'trace_path':str(trace),'trace_sha256':D(trace),'events':event_count,'complete_frames':complete_frames,'partial_terminal_events':event_count%len(caseorder),'complete_callback_stdout_path':str(stdoutfile),'complete_callback_stdout_sha256':D(stdoutfile),'first_success_callback_cycle':first_success_cycle,'first_fatal_callback_cycle':first_fatal_cycle,'fatal_events':fatal_events,'original_binary_sha256':D(binary),'original_log_sha256':D(out/(name+'.log'))};record['cases'].append(case);save();print(name,'original full-network trace captured',event_count,'events',complete_frames,'complete frames',case['partial_terminal_events'],'partial terminal events',flush=True)
record.update(status='passed_original_network_traces_all9',all_invocations_finished=True);save()
