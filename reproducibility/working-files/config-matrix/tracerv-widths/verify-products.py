from pathlib import Path
import json,hashlib,re,collections
r=Path.cwd();base=r/'.local/config-matrix';w=base/'tracerv-widths';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();current=sha(r/'.local/goldengate-circt-tests/goldengate-circt');rows=[]
for p in (base/'tracerv-native/rows').glob('*/result.json'):
 j=json.loads(p.read_text())
 if j['compiler_sha256']!=current:continue
 inputs=Path(j['input_dir']);a=json.loads((inputs/'FireSim.anno.json').read_text());expected=[x['widgetConstructorKey'] for x in a if x.get('widgetClass','')=='firechip.goldengateimplementations.TracerVBridgeModule']
 for name,h in j['inputs'].items():assert sha(inputs/name)==h
 if j['status']!='compiled':
  assert j['target']=='chipyard.MMIOScratchpadOnlyRocketConfig' and not any(x.get('widgetClass')=='midas.models.FASEDMemoryTimingModel' for x in a) and any(message in j['stderr_tail'] for message in ['FASED request limits need a positive 64-bit maxFlight constructor','TSI token mapping requires the Rocket MainMemory_0 constructor and five channels']),(p,j['stderr_tail'][-1200:])
  rows.append({'receipt':str(p),'target':j['target'],'platform':j['platform'],'status':'open_absent_fased_support'});continue
 d=p.parent/'candidate'
 for name,h in j['products'].items():assert sha(d/name)==h
 out=json.loads((d/'post-fame-tracerv-trigger-all.json').read_text());bridges=[x for x in out if x.get('widgetClass','')=='firechip.goldengateimplementations.TracerVBridgeModule'];assert [x['widgetConstructorKey'] for x in bridges]==expected
 clocks=lambda rows:[x['widgetConstructorKey'] for x in rows if x.get('widgetClass')=='midas.widgets.ClockBridgeModule']
 assert clocks(a)==clocks(out) and clocks(a)
 s=(d/'FireSim-generated.sv').read_text();header=(d/'FireSim-generated.const.h').read_text();components=[]
 for i,key in enumerate(expected):
  suffix='_'+str(i) if i else '';names=['GGTracerVTokenEngine'+suffix,'GGTracerVTriggerConfig'+suffix];bodies=[]
  for name in names:
   m=re.search(r'(?ms)^module '+name+r'\b.*?^endmodule',s);assert m,name;bodies.append(m[0])
  pc=key['iaddrWidth'];retire=key['retireWidth'];ports=lambda name,b:re.search(r'\b'+re.escape(name)+r'\b',b[:b.index(');')])
  assert ports('hPort_hBits_tiletrace_trace_retiredinsns_'+str(retire-1)+'_iaddr',bodies[0])
  assert f'triggerPCValVec_{retire-1}' in bodies[1]
  assert header.count('new tracerv_t(')==len(expected)
  # Module headers must carry the exact constructor PC width.
  from sys import path
  path.insert(0,str(r/'sims/firesim/sim/goldengate-circt/test/Transforms'))
  from HostMemoryCrossbarRTLTest import ports as parse_ports
  assert parse_ports(bodies[0])[f'hPort_hBits_tiletrace_trace_retiredinsns_0_iaddr']==('input',pc)
  assert parse_ports(bodies[1])['trace_iaddr']==('input',pc)
  components.append({'key':key,'engine_sha256':hashlib.sha256(bodies[0].encode()).hexdigest(),'bank_sha256':hashlib.sha256(bodies[1].encode()).hexdigest()})
 rows.append({'receipt':str(p),'target':j['target'],'platform':j['platform'],'profile':j['profile'],'status':'compiled','settings':j['settings'],'components':components,'clock_parameters':clocks(a),'constructor_snapshot_sha256':sha(d/'post-fame-tracerv-trigger-all.json'),'driver_counts':{'csv':header.count('new autocounter_t('),'assertions':header.count('new synthesized_assertions_t('),'prints':header.count('std::make_unique<synthesized_prints_t>')}})
(w/'production-verification.json').write_text(json.dumps({'compiler_sha256':current,'counts':dict(collections.Counter(x['status'] for x in rows)),'rows':rows},indent=2)+'\n');print(collections.Counter(x['status'] for x in rows))
