from pathlib import Path
import re
out=Path(__file__).resolve().parent
text=(out/'widget.sv').read_text();header=re.search(r'module GGPeekPokeReference\((.*?)\n\);',text,re.S)[1];header=re.sub(r'//[^\n]*','',header)
ports=[];direction=None;width=None
for chunk in header.split(','):
 m=re.fullmatch(r'\s*(?:(input|output)\s+(?:\[(\d+):0\]\s*)?)?(\w+)\s*',chunk);assert m,chunk
 if m[1]:direction=m[1];width=int(m[2])+1 if m[2] else 1
 ports.append((m[3],direction,width))
external=['input clock,hostReset,next_p_valid,captured_ready','input [10:0] next_p_bits','output next_p_ready,captured_valid,actualClock','output [3:0] captured_bits']
for name,d,w in ports:
 if name.startswith('ctrl_') or name.startswith('observe_'):external.append(f'{d} [{w-1}:0] {name}')
lines=['module TransportTop('+','.join(external)+');'];connections=[]
for name,d,w in ports:
 if name=='clock':v='clock'
 elif name=='reset':v='hostReset'
 elif name.startswith('hPort_'):
  lines.append(f'wire [{w-1}:0] {name};');v=name
 else:v=name
 connections.append(f'.{name}({v})')
lines+=['GGPeekPokeReference widget('+','.join(connections)+');']
cc=['.hostClock(clock)','.hostReset(hostReset)','.tick_sink_valid(1\'b1)','.tick_sink_bits(1\'b1)','.tick_sink_ready()',
    '.next_p_sink_valid(next_p_valid)','.next_p_sink_bits(next_p_bits)','.next_p_sink_ready(next_p_ready)',
    '.captured_source_valid(captured_valid)','.captured_source_bits(captured_bits)','.captured_source_ready(captured_ready)']
for n in ['reset','response']:
 for f in ['valid','bits','ready']:cc.append(f'.{n}_sink_{f}(hPort_{n}_{f})')
for f in ['valid','bits','ready']:cc.append(f'.request_source_{f}(hPort_request_{f})')
lines+=['Core core('+','.join(cc)+');']
s=(out/'native/post-fame-model-graph-boundary.sv').read_text();gates=re.findall(r'AbstractClockGate\s+(\w+)\s*\(',s);assert len(gates)==1
lines+=['assign actualClock=core.'+gates[0]+'.O;','endmodule','module AbstractClockGate(input I,CE,output O);reg enable;always_latch if(!I)enable=CE;assign O=I&enable;endmodule']
(out/'TransportTop.sv').write_text('\n'.join(lines)+'\n');print('Complete native PeekPoke + actual native FAME pin-source fixture connected')
