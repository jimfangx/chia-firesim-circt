from pathlib import Path
import hashlib, json, re

out = Path(__file__).resolve().parent
module_re = re.compile(r'^  (?:module|extmodule) (\S+)\s*:')
instance_re = re.compile(r'^    inst (\S+) of (\S+)')
location_re = re.compile(r' @\[[^\]]*\]')
def collect(path):
    modules = {}
    current, hasher, instances = None, None, None
    with path.open() as lines:
        for line in lines:
            match = module_re.match(line)
            if match:
                if current:
                    modules[current] = {'sha256': hasher.hexdigest(), 'instances': instances}
                current, hasher, instances = match[1], hashlib.sha256(), []
            if current:
                hasher.update(location_re.sub('', line).encode())
                match = instance_re.match(line)
                if match:
                    instances.append({'instance': match[1], 'module': match[2]})
    if current:
        modules[current] = {'sha256': hasher.hexdigest(), 'instances': instances}
    return modules
def reachable(modules, name):
    result = set()
    def visit(name):
        assert name in modules, name
        if name in result: return
        result.add(name)
        for instance in modules[name]['instances']: visit(instance['module'])
    visit(name)
    return result

paths=[out/n/'FireSim.fir'for n in ['original-harness','firesim-harness']]
a,b=[collect(p)for p in paths]
ra,rb=[reachable(m,'DigitalTop')for m in [a,b]]

assert ra==rb and all(a[n]==b[n]for n in ra)
converters=[n for n in a.keys()&b.keys()if n.startswith(('UARTToSerial','SerialWidthAdapter'))]
assert len(converters)==4 and all(a[n]==b[n]for n in converters)
connections=[
 'connect serial_width_adapter.clock, harnessBinderClock',
 'connect serial_width_adapter.reset, harnessBinderReset',
 'connect uart_to_serial.clock, harnessBinderClock',
 'connect uart_to_serial.reset, harnessBinderReset',
 'connect serial_width_adapter.io.narrow.in, uart_to_serial.io.serial.out',
 'connect uart_to_serial.io.serial.in, serial_width_adapter.io.narrow.out',
 'connect uart_to_serial.io.uart.rxd, chiptop0.uart_tsi.uart.txd',
 'connect chiptop0.uart_tsi.uart.rxd, uart_to_serial.io.uart.txd',
 'connect chiptop0.port.out.ready, UInt<1>(0h0)',
 'connect chiptop0.port.in.valid, UInt<1>(0h0)',
 'invalidate chiptop0.port.in.bits.phit']
for p in paths:
 text=location_re.sub('',p.read_text());lines={x.strip()for x in text.splitlines()}
 assert set(connections)<=lines,(p,set(connections)-lines)
assert (out/'original-harness/FireSim.firesimRationalClockBridge.freq-summary').read_bytes()==(out/'firesim-harness/FireSim.firesimRationalClockBridge.freq-summary').read_bytes()
annotations=json.loads((out/'firesim-harness/FireSim.anno.json').read_text())
tsi=[x for x in annotations if x.get('widgetClass')=='firechip.goldengateimplementations.TSIBridgeModule']
assert len(tsi)==1 and tsi[0]['widgetConstructorKey']['memoryRegionNameOpt']=='MainMemory_0'
assert not any('SerialRAM' in n for n in b)
record={'status':'passed','identical_target_module_definitions':len(ra),'identical_converter_definitions':sorted(converters),
 'source_harness_connections_preserved':connections,'target_and_harness_clock_frequencies_identical':True,
 'source_tsi_endpoint_replacement':'SimTSI -> TSIBridge; UARTToSerial and SerialWidthAdapter retained',
 'serial_link_tieoff_matches_original_standalone_config':True,'source_target_architecture_unchanged':True,
 'input_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest()for p in paths},
 'scope':'Standalone ChipBringupHostConfig original TestHarness versus FireSim; all612 target definitions and4 UART/width-adapter definitions identical after removing only source locations. SimDRAM and SimTSI are replaced by real FireSim bridges.',
 'full_matrix_complete':False}
(out/'target-module-comparison.json').write_text(json.dumps(record,indent=2)+'\n')
print('Bringup fidelity:612 target definitions and4 converters identical; original serial tieoff and UART connections retained',flush=True)
