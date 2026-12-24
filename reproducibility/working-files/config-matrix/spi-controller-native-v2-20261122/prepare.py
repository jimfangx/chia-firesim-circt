from pathlib import Path
import argparse, hashlib, json, re, subprocess, sys

root = Path('/scratch/jfx/fsim-circt')
parser=argparse.ArgumentParser()
parser.add_argument('--target',choices=['LargeSPIFlashROMRocketConfig','SmallSPIFlashRocketConfig'],required=True)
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
fields = {
 'ctrlA': [('valid',1),('bits.opcode',3),('bits.param',3),('bits.size',2),('bits.source',10),('bits.address',29),('bits.mask',8),('bits.data',64),('bits.corrupt',1)],
 'memA': [('valid',1),('bits.opcode',3),('bits.param',3),('bits.size',1),('bits.source',13),('bits.address',30),('bits.mask',1),('bits.data',8),('bits.corrupt',1)],
 'ctrlR': [('a.ready',1),('d.valid',1),('d.bits.opcode',3),('d.bits.param',2),('d.bits.size',2),('d.bits.source',10),('d.bits.sink',1),('d.bits.denied',1),('d.bits.data',64),('d.bits.corrupt',1)],
 'memR': [('a.ready',1),('d.valid',1),('d.bits.opcode',3),('d.bits.param',2),('d.bits.size',1),('d.bits.source',13),('d.bits.sink',1),('d.bits.denied',1),('d.bits.data',8),('d.bits.corrupt',1)]}
layout = {}
for name, entries in fields.items():
    offset = 0
    layout[name] = []
    for field, width in entries:
        layout[name].append({'name':field, 'width':width, 'lsb':offset})
        offset += width
    assert offset == {'ctrlA':121,'memA':61,'ctrlR':86,'memR':32}[name]
inputs = [('reset',1),('ctrlA',121),('ctrlDReady',1),('memA',61),('memDReady',1),('response',4)]
outputs = [('ctrlR',86),('memR',32),('request',11),('epoch',32)]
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
compiler=json.loads((root/'.local/config-matrix/hls-external-dependencies-v2-20261122/compiler.json').read_text())
assert digest(compiler['path'])==compiler['sha256']
commands=[[compiler['path'],str(fir),'--annotation-file',str(out/'controller.anno.json'),'--output-dir',str(out/'native'),'--rewrite-fame-model-graph-boundary'],
          [str(root/'.conda-env/riscv-tools/bin/firtool'),'--format=fir','--verilog','--disable-all-randomization',str(fir),'-o',str(out/'reference.sv')]]
record={'status':'running','compiler':compiler,'source_definitions':len(selected),'commands':commands,
        'input_sha256':{str(p):digest(p) for p in [source,fir,out/'controller.anno.json',Path(__file__)]},'steps':[],
        'scope':'Original12reachable TLSPIFlash definitions unchanged. Fixture adds only packed TileLink ports, digital pad request/response, reference/peripheral clocks and a reference-clock epoch monitor. Native FAME and independent direct source use the same unchanged original controller; runtime/protocol proof remains pending.','full_matrix_complete':False}
for i,cmd in enumerate(commands):
    with (out/(str(i)+'-emit.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
    record['steps'].append({'returncode':r.returncode})
    (out/'prepare-verification.json').write_text(json.dumps(record,indent=2)+'\n')
    assert r.returncode==0,(out/(str(i)+'-emit.log')).read_text()[-6000:]
record['status']='passed';record['output_sha256']={str(p):digest(p) for p in [out/'native/post-fame-model-graph-boundary.sv',out/'reference.sv']}
(out/'prepare-verification.json').write_text(json.dumps(record,indent=2)+'\n')
print('Original12module SPI controller source fidelity, native FAME and direct reference emitted',flush=True)
