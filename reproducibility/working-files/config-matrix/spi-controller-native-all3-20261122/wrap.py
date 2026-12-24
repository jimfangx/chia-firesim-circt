from pathlib import Path
import argparse, json, re

p=argparse.ArgumentParser();p.add_argument('--case',type=Path,required=True);a=p.parse_args()
out=a.case.resolve();root=Path('/scratch/jfx/fsim-circt')
widget=root/'.local/config-matrix/spi-peekpoke-transport-20261122/widget.sv'
s=widget.read_text();header=re.search(r'module GGPeekPokeReference\((.*?)\n\);',s,re.S)[1]
header=re.sub(r'//[^\n]*','',header);ports=[];direction=None;width=None
for chunk in header.split(','):
    m=re.fullmatch(r'\s*(?:(input|output)\s+(?:\[(\d+):0\]\s*)?)?(\w+)\s*',chunk);assert m,chunk
    if m[1]:direction=m[1];width=int(m[2])+1 if m[2] else 1
    ports.append((m[3],direction,width))
layout=json.loads((out/'layout.json').read_text())
external=['input clock,hostReset,tick_valid','input [1:0] tick_bits','output tick_ready,actualBaseClock,actualPeriphClock']
for name,width in layout['inputs']:
    if name=='response':continue
    external += [f'input [{width-1}:0] {name}_bits',f'input {name}_valid',f'output {name}_ready']
for name,width in layout['outputs']:
    if name=='request':continue
    external += [f'output [{width-1}:0] {name}_bits',f'output {name}_valid',f'input {name}_ready']
for name,d,w in ports:
    if name.startswith(('ctrl_','observe_')):external.append(f'{d} [{w-1}:0] {name}')
lines=['module ControllerTop('+','.join(external)+');'];connections=[]
for name,d,w in ports:
    if name=='clock':v='clock'
    elif name=='reset':v='hostReset'
    elif name.startswith('hPort_'):
        lines.append(f'wire [{w-1}:0] {name};');v=name
    else:v=name
    connections.append(f'.{name}({v})')
lines += ['GGPeekPokeReference widget('+','.join(connections)+');',"assign hPort_reset_ready=1'b1;"]
cc=['.hostClock(clock)','.hostReset(hostReset)','.tick_sink_valid(tick_valid)','.tick_sink_bits_clock(tick_bits[0])','.tick_sink_bits_periphClock(tick_bits[1])','.tick_sink_ready(tick_ready)']
for name,width in layout['inputs']:
    for field in ['valid','ready','bits']:
        v='hPort_response_'+field if name=='response' else name+'_'+field
        cc += [f'.{name}_sink_{field}({v})']
for name,width in layout['outputs']:
    for field in ['valid','ready','bits']:
        v='hPort_request_'+field if name=='request' else name+'_'+field
        cc += [f'.{name}_source_{field}({v})']
lines += ['Core core('+','.join(cc)+');']
native=(out/'native.sv').read_text();gates=re.findall(r'AbstractClockGate\s+(\w+)\s*\(',native)
assert 'clock_buffer' in gates and 'periphClock_buffer' in gates,gates
lines += ['assign actualBaseClock=core.clock_buffer.O;','assign actualPeriphClock=core.periphClock_buffer.O;',
          'endmodule','module AbstractClockGate(input I,CE,output O);reg enable;always_latch if(!I)enable=CE;assign O=I&enable;endmodule']
(out/'ControllerTop.sv').write_text('\n'.join(lines)+'\n')
print('Full native controller, two physical clock gates and complete PeekPoke AXI widget connected',flush=True)
