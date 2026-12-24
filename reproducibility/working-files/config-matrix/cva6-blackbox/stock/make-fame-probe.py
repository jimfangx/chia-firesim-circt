from pathlib import Path
import json,subprocess
root=Path.cwd();work=root/'.local/config-matrix/cva6-blackbox';out=work/'stock/fame-probe';out.mkdir(exist_ok=True)
contract=json.loads((work/'stock/typed-contract.json').read_text())['modules'][0]
source=root/'.local/config-matrix/baseline-corigine-fased-headers-current/inputs/a828c258ad7a15fcc48f85a7ab022737a6562cd49ddb8477466b0c7362056e94/blackboxes'/contract['source_sha256']/'CVA6CoreBlackbox.preprocessed.sv'
ports=contract['ports']
def typ(p):return 'Clock' if p['type']=='Clock' else 'UInt<'+str(p['width'])+'>'
def decl(p,trace=False):return '    '+p['direction']+' '+p['name']+' : '+('UInt<366>' if trace and p['name']=='trace_o' else typ(p))
lines=['FIRRTL version 1.2.0','circuit Top :','  extmodule CVA6CoreBlackbox :']+[decl(p) for p in ports]+['    defname = CVA6CoreBlackbox']+['    parameter '+p['name']+' = '+p['value'] for p in contract['parameters']]
lines+=['  module Core :']+[decl(p,True) for p in ports]+['    output aliasClock : Clock','    inst cpu of CVA6CoreBlackbox','    aliasClock <= clk_i']
for p in ports:
 n=p['name'];lines+=['    '+(f'cpu.{n} <= {n}' if p['direction']=='input' else f'{n} <= '+('cat(bits(cpu.trace_o,367,185),bits(cpu.trace_o,183,1))' if n=='trace_o' else f'cpu.{n}'))]
lines+=['  module Top :','    input hostClock : Clock','    input hostReset : UInt<1>']+[decl(p,True) for p in ports]+['    output aliasClock : Clock','    inst core of Core','    aliasClock <= core.aliasClock']
for p in ports:
 n=p['name'];lines+=['    '+(f'core.{n} <= {n}' if p['direction']=='input' else f'{n} <= core.{n}')]
(out/'probe.fir').write_text('\n'.join(lines)+'\n')
prefix='midas.passes.fame.'
annos=[dict({'class':prefix+'FAMEHostClock'},target='~Top|Top>hostClock'),dict({'class':prefix+'FAMEHostReset'},target='~Top|Top>hostReset'),dict({'class':prefix+'FAMETransformAnnotation'},target='~Top|Core'),{'class':'firrtl.transforms.BlackBoxPathAnno','target':'Top.CVA6CoreBlackbox','path':str(source)},dict({'class':prefix+'FAMEChannelPortsAnnotation'},localName='tick',ports=['~Top|Core>clk_i']),dict({'class':prefix+'FAMEChannelConnectionAnnotation'},globalName='tick',channelInfo={'class':prefix+'TargetClockChannel','clockInfo':[{'name':'cpu','multiplier':1,'divisor':1}],'perClockMFMR':[1]},sinks=['~Top|Top>clk_i'])]
for p in ports:
 n=p['name']
 if n=='clk_i':continue
 annos.append(dict({'class':prefix+'FAMEChannelPortsAnnotation'},localName=n,clockPort='~Top|Core>aliasClock',ports=['~Top|Core>'+n]))
 annos.append(dict({'class':prefix+'FAMEChannelConnectionAnnotation'},globalName=n,channelInfo={'class':prefix+'PipeChannel','latency':0},clock='~Top|Top>aliasClock',**{('sinks' if p['direction']=='input' else 'sources'):['~Top|Top>'+n]}))
(out/'probe.anno.json').write_text(json.dumps(annos,indent=2)+'\n')
print(out)
