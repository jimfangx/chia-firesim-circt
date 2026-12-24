from pathlib import Path
import json

root = Path('/scratch/jfx/fsim-circt')
work = Path(__file__).resolve().parent
out = work / 'fame-probe'
out.mkdir(exist_ok=False)
contract = json.loads((work / 'contract.json').read_text())['modules'][0]
ports = contract['ports']
def typ(port): return 'Clock' if port['type'] == 'Clock' else 'UInt<' + str(port['width']) + '>'
def decl(port): return '    ' + port['direction'] + ' ' + port['name'] + ' : ' + typ(port)
lines = ['FIRRTL version 1.2.0', 'circuit Top :', '  extmodule RoccBlackBox :']
lines += [decl(p) for p in ports] + ['    defname = RoccBlackBox']
lines += ['    parameter ' + p['name'] + ' = ' + p['value'] for p in contract['parameters']]
lines += ['  module Core :'] + [decl(p) for p in ports]
lines += ['    output aliasClock : Clock', '    inst cpu of RoccBlackBox', '    aliasClock <= clock']
for port in ports:
    name = port['name']
    lines.append('    ' + (f'cpu.{name} <= {name}' if port['direction'] == 'input' else f'{name} <= cpu.{name}'))
lines += ['  module Top :', '    input hostClock : Clock', '    input hostReset : UInt<1>']
lines += [decl(p) for p in ports]
lines += ['    output aliasClock : Clock', '    inst core of Core', '    aliasClock <= core.aliasClock']
for port in ports:
    name = port['name']
    lines.append('    ' + (f'core.{name} <= {name}' if port['direction'] == 'input' else f'{name} <= core.{name}'))
(out / 'probe.fir').write_text('\n'.join(lines) + '\n')
prefix = 'midas.passes.fame.'
annotations = [
    {'class': prefix + 'FAMEHostClock', 'target': '~Top|Top>hostClock'},
    {'class': prefix + 'FAMEHostReset', 'target': '~Top|Top>hostReset'},
    {'class': prefix + 'FAMETransformAnnotation', 'target': '~Top|Core'},
    {'class': 'firrtl.transforms.BlackBoxInlineAnno', 'target': 'Top.RoccBlackBox',
     'name': 'RoccBlackBox.v', 'text': (work / 'RoccBlackBox.v').read_text()},
    {'class': prefix + 'FAMEChannelPortsAnnotation', 'localName': 'tick', 'ports': ['~Top|Core>clock']},
    {'class': prefix + 'FAMEChannelConnectionAnnotation', 'globalName': 'tick',
     'channelInfo': {'class': prefix + 'TargetClockChannel', 'clockInfo': [
         {'name': 'cpu', 'multiplier': 1, 'divisor': 1}], 'perClockMFMR': [1]}, 'sinks': ['~Top|Top>clock']}]
for port in ports:
    name = port['name']
    if name == 'clock': continue
    annotations += [
        {'class': prefix + 'FAMEChannelPortsAnnotation', 'localName': name,
         'clockPort': '~Top|Core>aliasClock', 'ports': ['~Top|Core>' + name]},
        {'class': prefix + 'FAMEChannelConnectionAnnotation', 'globalName': name,
         'channelInfo': {'class': prefix + 'PipeChannel', 'latency': 0}, 'clock': '~Top|Top>aliasClock',
         'sinks' if port['direction'] == 'input' else 'sources': ['~Top|Top>' + name]}]
(out / 'probe.anno.json').write_text(json.dumps(annotations, indent=2) + '\n')
print('RoCC FAME source fixture prepared: full 151-port signature, 150 data channels')
