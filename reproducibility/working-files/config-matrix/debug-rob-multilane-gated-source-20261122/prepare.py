from pathlib import Path
import re,json,hashlib
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
inputs=root/'.local/config-matrix/current-frontend-debugrob-eligibility-20261120/inputs'
cases={}
for receipt in sorted(inputs.glob('*/result.json')):
 d=json.loads(receipt.read_text());s=(receipt.parent/'FireSim.fir').read_text();mods=list(re.finditer(r'^  (?:ext)?module (\w+)\b',s,re.M));endpoints=[]
 for i,m in enumerate(mods):
  body=s[m.end():mods[i+1].start() if i+1<len(mods) else len(s)]
  for im in re.finditer(r'^([ \t]+)inst (\w+) of (DebugROB(?:PushTrace|PushWb|PopTrace))(?:_\d+)?\b',body,re.M):
   indent,inst,kind=im.groups()
   # Exact original port drivers establish the same original clock/reset/hart
   # within each parent. Independent FPU push WB is retained as its own entry.
   drivers={}
   for port in ['clock','reset','hartid']:
    match=re.search(r'^[ \t]+connect '+re.escape(inst)+r'\.'+port+r', ([^\n]+)',body,re.M);assert match,(d['target'],inst,port);drivers[port]=re.sub(r' @\[.*','',match[1])
   endpoints.append({'kind':kind,'instance':inst,'parent':m[1],'drivers':drivers,'conditional_instance':len(indent)>4,'indent':len(indent)})
 key=tuple(e['kind'] for e in endpoints);assert key
 if key not in cases:cases[key]={'targets':[],'endpoints':endpoints,'source_inputs':[]}
 cases[key]['targets'].append(d['target']);cases[key]['source_inputs'].extend([str(receipt),str(receipt.parent/'FireSim.fir')])
for index,case in enumerate(cases.values()):
 case['name']='shape'+str(index);directory=out/case['name'];directory.mkdir(exist_ok=True);ep=case['endpoints'];n=len(ep);assert n<32
 ports=[f'input [{n-1}:0] clocks'];instances=[];pop=[];pushMask=0;popMask=0;reqWidths=[]
 for i,e in enumerate(ep):
  kind=e['kind'];width={'DebugROBPushTrace':873,'DebugROBPushWb':610,'DebugROBPopTrace':33}[kind];reqWidths.append(width);ports.append(f'input [{width-1}:0] request_{i}')
  params=[f'.clock(clocks[{i}])',f'.reset(request_{i}[0])',f'.hartid(request_{i}[32:1])']
  if kind=='DebugROBPushTrace':
   params += [f'.should_wb(request_{i}[33])',f'.has_wb(request_{i}[34])',f'.wb_tag(request_{i}[98:35])']
   for name,lo,hi in [('valid',0,0),('iaddr',1,64),('insn',65,128),('priv',129,131),('exception',132,132),('interrupt',133,133),('cause',134,197),('tval',198,261),('wdata',262,773)]:params.append(f'.trace_{name}(request_{i}[{99+hi}:{99+lo}])')
   pushMask|=1<<i
  elif kind=='DebugROBPushWb':params += [f'.valid(request_{i}[33])',f'.wb_tag(request_{i}[97:34])',f'.wb_data(request_{i}[609:98])'];pushMask|=1<<i
  else:
   pop.append(i);popMask|=1<<i;ports.append(f'output [773:0] response_{i}')
   for name,lo,hi in [('valid',0,0),('iaddr',1,64),('insn',65,128),('priv',129,131),('exception',132,132),('interrupt',133,133),('cause',134,197),('tval',198,261),('wdata',262,773)]:params.append(f'.trace_{name}(response_{i}[{hi}:{lo}])')
  instances.append(kind+' '+e['parent']+'__'+e['instance']+'('+','.join(params)+');')
 (directory/'DebugROBMultiHostTop.sv').write_text('module DebugROBMultiHostTop(\n'+',\n'.join(ports)+'\n);\n'+'\n'.join(instances)+'\nendmodule\n')
 code='#pragma once\n#include "VDebugROBMultiHostTop.h"\n#include <vector>\n'
 code+=f'constexpr unsigned endpointCount={n},pushMask={pushMask},popMask={popMask},gatedWB={next(i for i,e in enumerate(ep) if e["kind"]=="DebugROBPushWb")};\n'
 code+='static const std::vector<unsigned> requestWidths={'+','.join(map(str,reqWidths))+'};\n'
 code+='static const std::vector<unsigned> popIndices={'+','.join(map(str,pop))+'};\n'
 code+='static void set_request(VDebugROBMultiHostTop &dut,unsigned endpoint,const std::vector<uint32_t> &data){switch(endpoint){\n'
 for i,w in enumerate(reqWidths):
  if w<=64:code+=f'case {i}:dut.request_{i}=uint64_t(data[0])|(uint64_t(data[1])<<32);break;\n'
  else:code+=f'case {i}:for(unsigned j=0;j<{(w+31)//32};j++)dut.request_{i}[j]=data[j];break;\n'
 code+='default:std::abort();}}\nstatic std::vector<uint32_t> responses(VDebugROBMultiHostTop &dut){std::vector<uint32_t> result;\n'
 for i in pop:code+=f'for(unsigned j=0;j<25;j++)result.push_back(dut.response_{i}[j]);\n'
 code+='return result;}\n'
 (directory/'access.h').write_text(code)
 case['path']=str(directory)
D=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
(out/'source-shapes.json').write_text(json.dumps({'status':'prepared','cases':list(cases.values()),'input_sha256':{p:D(p) for c in cases.values() for p in c['source_inputs']},'scope':'Original five recorded target DPI instance counts/order/clock-reset-hart drivers; isolate exact original source component only, not a full target or native adapter proof.'},indent=2)+'\n')
