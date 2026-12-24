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
print('Target defs',len(ra),len(rb),'changed',[n for n in ra&rb if a[n]!=b[n]],'added',rb-ra,'removed',ra-rb,flush=True)
converters=[n for n in a.keys()&b.keys() if n.startswith(('UARTToSerial','SerialWidthAdapter'))]
print('Converters',[(n,a[n]==b[n])for n in sorted(converters)],flush=True)
