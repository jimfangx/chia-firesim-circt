from pathlib import Path
import re,json
out=Path(__file__).resolve().parent
meta=json.loads((out/'backend/generation.json').read_text())['metadata'];ep=meta['endpoints'];pop=[i for i,e in enumerate(ep) if e['kind']=='pop_trace'];total=sum(e['request_width']-1 for e in ep)+2
text=(out/'widget.sv').read_text();header=re.search(r'module GGPeekPokeReference\((.*?)\n\);',text,re.S)[1];header=re.sub(r'//[^\n]*','',header);ports=[];direction=None;width=None
for chunk in header.split(','):
 m=re.fullmatch(r'\s*(?:(input|output)\s+(?:\[(\d+):0\]\s*)?)?(\w+)\s*',chunk);assert m,chunk
 if m[1]:direction=m[1];width=int(m[2])+1 if m[2] else 1
 ports.append((m[3],direction,width))
external=['input clock,hostReset,next_p_valid',f'input [{total-1}:0] next_p_bits','output next_p_ready,actualClock,shimClock,wbClock']
for name,d,w in ports:
 if name.startswith('ctrl_') or name.startswith('observe_'):external.append(f'{d} [{w-1}:0] {name}')
lines=['module TransportTop('+','.join(external)+');'];connections=[]
for name,d,w in ports:
 if name=='clock':v='clock'
 elif name=='reset':v='hostReset'
 elif name.startswith('hPort_'):lines.append(f'wire [{w-1}:0] {name};');v=name
 else:v=name
 connections.append(f'.{name}({v})')
lines+=['GGPeekPokeReference widget('+','.join(connections)+');']
cc=['.hostClock(clock)','.hostReset(hostReset)',".tick_sink_valid(1'b1)",".tick_sink_bits(1'b1)",'.tick_sink_ready()', '.stimulus_sink_valid(next_p_valid)','.stimulus_sink_bits(next_p_bits)','.stimulus_sink_ready(next_p_ready)']
for name in ['reset']+[f'response_{i}' for i in pop]:
 for f in ['valid','bits','ready']:
  if name=='reset' and f=='bits':continue # Unused target PP reset optimized out by firtool.
  cc.append(f'.{name}_sink_{f}(hPort_{name}_{f})')
for name in ['request_'+str(i) for i in range(len(ep))]+[f'captured_{i}' for i in pop]:
 for f in ['valid','bits','ready']:cc.append(f'.{name}_source_{f}(hPort_{name}_{f})')
lines+=['Core core('+','.join(cc)+');','assign actualClock=core.clock_buffer.O;','assign shimClock=core.gate.O;','assign wbClock=core.wb_gate.O;','endmodule',"module AbstractClockGate(input I,CE,output O);reg enable;always_latch if(!I)enable=CE;assign O=I&enable;endmodule"]
(out/'TransportTop.sv').write_text('\n'.join(lines)+'\n')
# Layout follows exact native PeekPokeLayout/MCR ordering: first5 fixed MMIO,
# poke chunks in order, peek chunks in order, final PRECISE_PEEKABLE flag.
key=json.loads((out/'key.json').read_text());word=5;mapping={}
for direction in ['pokes','peeks']:
 for p in key[direction]:
  chunks=(p['fieldWidth']+31)//32;mapping[p['name']]={'address':word*4,'chunks':chunks,'direction':direction};word+=chunks
mapping['precise']={'address':word*4};(out/'addresses.json').write_text(json.dumps(mapping,indent=2)+'\n')
(out/'ports.h').write_text('#pragma once\n#include "bridges/peek_poke.h"\ninline peek_poke_t::PortMap fixture_inputs(){return {'+','.join('{"'+n+'",{'+str(v['address'])+','+str(v['chunks'])+'}}' for n,v in mapping.items() if v.get('direction')=='pokes')+'};}\ninline peek_poke_t::PortMap fixture_outputs(){return {'+','.join('{"'+n+'",{'+str(v['address'])+','+str(v['chunks'])+'}}' for n,v in mapping.items() if v.get('direction')=='peeks')+'};}\nconstexpr unsigned preciseAddress='+str(mapping['precise']['address'])+';\n')
