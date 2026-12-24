from pathlib import Path
import sys,json,re,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;sys.path.insert(0,str(root/'automation/config_matrix'))
from debug_rob_backend import generate,FIELDS,WIDTHS
from debug_rob_fidelity import bodies
from source_backend_sdk import copy_sdk
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();load=lambda p:json.loads(Path(p).read_text())
f=next(f for f in (root/'.local/config-matrix/debug-rob-public-matrix-20261122').glob('rows/*/result.json') if load(f)['target']=='chipyard.Shuttle3WideCosimConfig' and load(f)['platform']=='f2');row=load(f);source=Path(row['input_dir']);meta_file=next(source.glob('*.debugrob.json'));meta=load(meta_file);eps=meta['endpoints'];assert len(eps)==12
proof=root/'.local/config-matrix/debug-rob-public-fidelity-20261122/verification.json';assert load(proof)['status']=='passed'
generate(meta_file,source/'FireSim.anno.json',out/'backend');copy_sdk(out/'sdk')
modules=bodies(source/'FireSim.fir');definitions=[];receipts=[]
# Exact generated shim bodies, with only explicit aliases for the legacy
# boring request/response endpoints. Remove those additions to recover each
# original body byte-for-byte after source-location stripping.
for n in dict.fromkeys(e['clock'].split('/')[-1].split(':')[1].split('>')[0] for e in eps):
 original=modules[n];lines=original.splitlines(True);pos=next(i for i,l in enumerate(lines) if l.startswith('    output io :'))+1
 additions=['    output export_request : UInt<'+str(WIDTHS[next(e['kind'] for e in eps if ':'+n+'>' in e['clock'])])+'>\n']
 if 'PopTrace' in n:additions.append('    input export_response : UInt<774>\n')
 lines[pos:pos]=additions;modified=''.join(lines)+'    connect export_request, request\n'+('    connect response, export_response\n' if 'PopTrace' in n else '')
 restored=modified
 for a in additions:restored=restored.replace(a,'',1)
 restored=restored[:-(len('    connect export_request, request\n')+(len('    connect response, export_response\n') if 'PopTrace' in n else 0))]
 assert restored==original
 definitions.append(modified);receipts.append({'module':n,'original_body_sha256':hashlib.sha256(original.encode()).hexdigest(),'only_added_request_response_alias_ports':True})
widths=[WIDTHS[e['kind']]-1 for e in eps];total=sum(widths);offsets=[];offset=0
for w in widths:offsets.append(offset);offset+=w
ports=['input clock : Clock','input reset : UInt<1>',f'input stimulus : UInt<{total+2}>']
for i,e in enumerate(eps):
 ports.append(f'output request_{i} : UInt<{WIDTHS[e["kind"]]}>')
 if e['kind']=='pop_trace':ports.append(f'input response_{i} : UInt<774>')
ports += [f'output captured_{i} : UInt<774>' for i,e in enumerate(eps) if e['kind']=='pop_trace'] + ['output aliasClock : Clock']
ops=[f'reg post : UInt<{total+2}>, clock','connect post, stimulus','connect aliasClock, clock','inst gate of AbstractClockGate','connect gate.I, clock',f'connect gate.CE, bits(stimulus, {total}, {total})','inst wb_gate of AbstractClockGate','connect wb_gate.I, gate.O',f'connect wb_gate.CE, bits(stimulus, {total+1}, {total+1})']
for i,e in enumerate(eps):
 module=e['clock'].split('/')[-1].split(':')[1].split('>')[0];lo=offsets[i]
 ops += [f'inst e{i} of {module}',f'connect e{i}.io.clock, '+('wb_gate.O' if i==next(j for j,x in enumerate(eps) if x['kind']=='push_wb') else 'gate.O')]
 src='post' if e['kind']=='pop_trace' else 'stimulus'
 fields=[('reset',0,0),('hartid',1,32)]
 if e['kind']=='push_trace':fields+=[('should_wb',33,33),('has_wb',34,34),('wb_tag',35,98)]+[('trace.'+n,a+99,b+99) for n,a,b in FIELDS]
 elif e['kind']=='push_wb':fields+=[('valid',33,33),('wb_tag',34,97),('wb_data',98,609)]
 else:
  ops.append(f'connect e{i}.export_response, response_{i}')
  # Every field is reassembled explicitly; this is the actual generated
  # shim output type/REG, not an independently implemented response register.
  names=[]
  for n,a,b in FIELDS:names.append('e'+str(i)+'.io.trace.'+n)
  packed=names[0]
  for n in names[1:]:packed=f'cat({n}, {packed})'
  ops.append(f'connect captured_{i}, '+packed)
 for field,a,b in fields:ops.append(f'connect e{i}.io.{field}, bits({src}, {lo+b}, {lo+a})')
 ops.append(f'connect request_{i}, e{i}.export_request')
core='  module Core :\n'+''.join('    '+p+'\n' for p in ports)+'\n'+''.join('    '+op+'\n' for op in ops)+'\n'
topports=['input hostClock : Clock','input hostReset : UInt<1>']+ports
top='  module Top :\n'+''.join('    '+p+'\n' for p in topports)+'\n    inst core of Core\n'
for p in ports:
 direction,name=p.split()[:2];top+='    connect '+('core.'+name+', '+name if direction=='input' else name+', core.'+name)+'\n'
ext='  extmodule AbstractClockGate :\n    input I : Clock\n    input CE : UInt<1>\n    output O : Clock\n    defname = AbstractClockGate\n\n'
(out/'core.fir').write_text('FIRRTL version 3.2.0\ncircuit Top :\n'+ext+''.join(definitions)+core+top)
ann=[{'class':'midas.passes.fame.FAMEHostClock','target':'~Top|Top>hostClock'},{'class':'midas.passes.fame.FAMEHostReset','target':'~Top|Top>hostReset'},{'class':'midas.passes.fame.FAMETransformAnnotation','target':'~Top|Core'},{'class':'midas.passes.fame.FAMEChannelPortsAnnotation','localName':'tick','ports':['~Top|Core>clock']},{'class':'midas.passes.fame.FAMEChannelConnectionAnnotation','globalName':'tick','channelInfo':{'class':'midas.passes.fame.TargetClockChannel','clockInfo':[{'name':'core','multiplier':1,'divisor':1}],'perClockMFMR':[1]},'sinks':['~Top|Top>clock']}]
for p in ports:
 direction,name=p.split()[:2]
 if name in ['clock','aliasClock']:continue
 ann+=[{'class':'midas.passes.fame.FAMEChannelPortsAnnotation','localName':name,'clockPort':'~Top|Core>aliasClock','ports':['~Top|Core>'+name]},{'class':'midas.passes.fame.FAMEChannelConnectionAnnotation','globalName':name,'channelInfo':{'class':'midas.passes.fame.PipeChannel','latency':0},'clock':'~Top|Top>aliasClock',('sinks' if direction=='input' else 'sources'):['~Top|Top>'+name]}]
(out/'core.anno.json').write_text(json.dumps(ann,indent=2)+'\n')
key=next(a['widgetConstructorKey'] for a in load(source/'FireSim.anno.json') if a.get('widgetClass')=='midas.widgets.PeekPokeBridgeModule')
# Use short fixture channel names but exact original endpoint widths/order.
key={'class':'firesim.lib.bridges.PeekPokeKey','maxChannelDecoupling':2,'pokes':[{'name':'reset','fieldWidth':1,'tpe':{'typeString':'UInt','width':{'width':1}}}], 'peeks':[]}
for i,e in enumerate(eps):
 key['peeks'].append({'name':f'request_{i}','fieldWidth':WIDTHS[e['kind']],'tpe':{'typeString':'UInt','width':{'width':WIDTHS[e['kind']]}}})
 if e['kind']=='pop_trace':key['pokes'].append({'name':f'response_{i}','fieldWidth':774,'tpe':{'typeString':'UInt','width':{'width':774}}})

for i,e in enumerate(eps):
 if e['kind']=='pop_trace':key['peeks'].append({'name':f'captured_{i}','fieldWidth':774,'tpe':{'typeString':'UInt','width':{'width':774}}})
(out/'key.json').write_text(json.dumps(key,indent=2)+'\n')
# Production endpoints bind to the fixture aliases; original metadata retained
# above by the source model generation receipt.
(out/'endpoints.h').write_text('#pragma once\n#include "debug_rob_cycle_coordinator.h"\ninline std::vector<debug_rob_endpoint> endpoints(){return {'+','.join('{debug_rob_kind::'+e['kind']+',"request_'+str(i)+'","'+('response_'+str(i) if e['kind']=='pop_trace' else '')+'"}' for i,e in enumerate(eps))+'};}\n')
(out/'shape.h').write_text('#pragma once\n#include <vector>\n'+f'constexpr unsigned endpointCount={len(eps)},pushMask={sum(1<<i for i,e in enumerate(eps) if e["kind"]!="pop_trace")},popMask={sum(1<<i for i,e in enumerate(eps) if e["kind"]=="pop_trace")},gatedWB={next(i for i,e in enumerate(eps) if e["kind"]=="push_wb")},stimulusWidth={total+2};\n'+'static const std::vector<unsigned> requestWidths={'+','.join(map(str,widths))+'};\nstatic const std::vector<unsigned> requestOffsets={'+','.join(map(str,offsets))+'};\nstatic const std::vector<unsigned> popIndices={'+','.join(str(i) for i,e in enumerate(eps) if e['kind']=='pop_trace')+'};\n')
record={'status':'prepared','input_sha256':{str(p):D(p) for p in [Path(__file__),f,proof,source/'FireSim.fir',meta_file]},'shims':receipts,'source_endpoint_order':[e['kind'] for e in eps],'stimulus_width':total+2,'scope':'Exact emitted Shuttle3Wide shim bodies with request/response alias ports, original module hierarchy preserved. Core fixture supplies payloads and controls clocks through two original-style gates. Native FAME/PeekPoke transport only, not original Rocket/FPU functional stimulus coverage.','full_matrix_complete':False};(out/'fixture.json').write_text(json.dumps(record,indent=2)+'\n');print('Prepared exact emitted shim native transport fixture',flush=True)
