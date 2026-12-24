from pathlib import Path
import argparse, hashlib, json, re, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
parser=argparse.ArgumentParser()
parser.add_argument('--target',choices=['LargeSPIFlashROMRocketConfig','SmallSPIFlashRocketConfig','ManyPeripheralsRocketConfig'],required=True)
parser.add_argument('--output',type=Path,required=True)
args=parser.parse_args()
out=args.output.resolve();out.mkdir(parents=True,exist_ok=False)
sys.path.insert(0, str(root / 'automation/config_matrix'))
from hardware_fidelity import collect, reachable, compare
digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
source = root / '.local/config-matrix/spi-flash-frontend-20261122/elaborations' / (args.target+'-firesim') / 'FireSim.fir'
text = source.read_text()
modules = collect(source)
selected = reachable(modules, 'TLSPIFlash')
assert len(selected) == 12 and not any(modules[n]['external'] for n in selected)
parts = re.split(r'(?=^  (?:module|extmodule) )', text, flags=re.M)
definitions = ''.join(p for p in parts[1:] if re.match(r'  (?:module|extmodule) (\S+)', p)[1] in selected)
header=re.search(r'^  module TLSPIFlash :(.*?)(?=^    inst )',text,re.M|re.S)[0]
controlSourceBits=int(re.search(r'control_xing_in.*?source : UInt<(\d+)>',header,re.S)[1])
memorySourceBits=int(re.search(r'mem_xing_in.*?source : UInt<(\d+)>',header,re.S)[1])
fields = {
 'ctrlA': [('valid',1),('bits.opcode',3),('bits.param',3),('bits.size',2),('bits.source',controlSourceBits),('bits.address',29),('bits.mask',8),('bits.data',64),('bits.corrupt',1)],
 'memA': [('valid',1),('bits.opcode',3),('bits.param',3),('bits.size',1),('bits.source',memorySourceBits),('bits.address',30),('bits.mask',1),('bits.data',8),('bits.corrupt',1)],
 'ctrlR': [('a.ready',1),('d.valid',1),('d.bits.opcode',3),('d.bits.param',2),('d.bits.size',2),('d.bits.source',controlSourceBits),('d.bits.sink',1),('d.bits.denied',1),('d.bits.data',64),('d.bits.corrupt',1)],
 'memR': [('a.ready',1),('d.valid',1),('d.bits.opcode',3),('d.bits.param',2),('d.bits.size',1),('d.bits.source',memorySourceBits),('d.bits.sink',1),('d.bits.denied',1),('d.bits.data',8),('d.bits.corrupt',1)]}
layout = {}
for name, entries in fields.items():
    offset = 0
    layout[name] = []
    for field, width in entries:
        layout[name].append({'name':field, 'width':width, 'lsb':offset})
        offset += width
    assert offset == {'ctrlA':111+controlSourceBits,'memA':48+memorySourceBits,'ctrlR':76+controlSourceBits,'memR':19+memorySourceBits}[name]
inputs = [('reset',1),('ctrlA',111+controlSourceBits),('ctrlDReady',1),('memA',48+memorySourceBits),('memDReady',1),('response',4)]
outputs = [('ctrlR',76+controlSourceBits),('memR',19+memorySourceBits),('request',11),('epoch',32)]
lines = ['  module Core :','    input clock : Clock','    input periphClock : Clock']
for name,width in inputs: lines += [f'    input {name} : UInt<{width}>']
for name,width in outputs: lines += [f'    output {name} : UInt<{width}>']
lines += ['    output aliasClock : Clock','    inst device of TLSPIFlash','    device.clock <= periphClock','    device.reset <= reset',
          '    aliasClock <= clock','    reg baseCount : UInt<32>, clock with :','      reset => (reset, UInt<32>(0))',
          '    baseCount <= add(baseCount, UInt<1>(1))','    epoch <= baseCount']
for name,prefix in [('ctrlA','device.auto.control_xing_in.a'),('memA','device.auto.mem_xing_in.a')]:
    for field in layout[name]:
        lo=field['lsb'];hi=lo+field['width']-1
        lines += [f'    {prefix}.{field["name"]} <= bits({name}, {hi}, {lo})']
for name,prefix in [('ctrlR','device.auto.control_xing_in'),('memR','device.auto.mem_xing_in')]:
    values=[prefix+'.'+f['name'] for f in reversed(layout[name])]
    expr=values[0]
    for value in values[1:]:expr=f'cat({expr}, {value})'
    lines += [f'    {name} <= {expr}']
lines += ['    device.auto.control_xing_in.d.ready <= ctrlDReady','    device.auto.mem_xing_in.d.ready <= memDReady']
for i in range(4):lines += [f'    device.auto.io_out.dq[{i}].i <= bits(response, {i}, {i})']
values=[f'device.auto.io_out.dq[{i}].oe' for i in range(3,-1,-1)] + [f'device.auto.io_out.dq[{i}].o' for i in range(3,-1,-1)] + ['reset','device.auto.io_out.cs[0]','device.auto.io_out.sck']
expr=values[0]
for value in values[1:]:expr=f'cat({expr}, {value})'
lines += [f'    request <= {expr}','  module Top :','    input hostClock : Clock','    input hostReset : UInt<1>',
          '    input clock : Clock','    input periphClock : Clock']
for name,width in inputs:lines += [f'    input {name} : UInt<{width}>']
for name,width in outputs:lines += [f'    output {name} : UInt<{width}>']
lines += ['    output aliasClock : Clock','    inst core of Core','    core.clock <= clock','    core.periphClock <= periphClock']
for name,width in inputs:lines += [f'    core.{name} <= {name}']
for name,width in outputs:lines += [f'    {name} <= core.{name}']
lines += ['    aliasClock <= core.aliasClock']
fir=out/'controller.fir'
lines=[re.sub(r'^    (.*?) <= (.*)$',r'    connect \1, \2',line) for line in lines]
fir.write_text(text.splitlines()[0]+'\ncircuit Top :\n'+definitions+'\n'.join(lines)+'\n')
fidelity=compare(source,fir,'TLSPIFlash');assert fidelity['status']=='passed'
(out/'source-fidelity.json').write_text(json.dumps(fidelity,indent=2)+'\n')
anno=[{'class':'midas.passes.fame.FAMEHostClock','target':'~Top|Top>hostClock'},
      {'class':'midas.passes.fame.FAMEHostReset','target':'~Top|Top>hostReset'},
      {'class':'midas.passes.fame.FAMETransformAnnotation','target':'~Top|Core'},
      {'class':'midas.passes.fame.FAMEChannelPortsAnnotation','localName':'tick','ports':['~Top|Core>clock','~Top|Core>periphClock']},
      {'class':'midas.passes.fame.FAMEChannelConnectionAnnotation','globalName':'tick',
       'channelInfo':{'class':'midas.passes.fame.TargetClockChannel','clockInfo':[{'name':'reference','multiplier':1,'divisor':1},{'name':'periph','multiplier':1,'divisor':2}], 'perClockMFMR':[1,1]},
       'sinks':['~Top|Top>clock','~Top|Top>periphClock']}]
for isinput, ports in [(True,inputs),(False,outputs)]:
    for name,width in ports:
        anno += [{'class':'midas.passes.fame.FAMEChannelPortsAnnotation','localName':name,'clockPort':'~Top|Core>aliasClock','ports':['~Top|Core>'+name]},
                 {'class':'midas.passes.fame.FAMEChannelConnectionAnnotation','globalName':name,
                  'channelInfo':{'class':'midas.passes.fame.PipeChannel','latency':0},'clock':'~Top|Top>aliasClock',
                  'sinks' if isinput else 'sources':['~Top|Top>'+name]}]
(out/'controller.anno.json').write_text(json.dumps(anno,indent=2)+'\n')
(out/'layout.json').write_text(json.dumps({'inputs':inputs,'outputs':outputs,'fields':layout},indent=2)+'\n')
print('Original source definitions extracted without edits',args.target,len(selected),flush=True)
