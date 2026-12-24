from pathlib import Path
import collections, hashlib, json, re, xml.etree.ElementTree as ET

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
text = (out / 'flat.mlir').read_text()
line = next(line for line in text.splitlines() if 'firrtl.extmodule' in line)
parameters_text, ports_text = line.split('>(', 1)
parameters = [{'name': name, 'firrtl_type': kind, 'value': value}
              for name, kind, value in re.findall(r'(\w+): (ui\d+) = (\d+)', parameters_text)]
ports = []
for direction, name, kind, width in re.findall(r'(in|out) (\w+): !firrtl\.(uint|clock|reset)(?:<(\d+)>)?', ports_text):
    ports.append({'name': name, 'direction': 'input' if direction == 'in' else 'output',
                  'type': 'Clock' if kind == 'clock' else 'UInt', 'width': int(width or 1)})
assert len(parameters) == 13
tree = ET.parse(out / 'source.xml').getroot()
module = tree.find('./netlist/module')
xml_ports = {v.attrib['name']: v.attrib['dir'] for v in module.findall('var') if 'dir' in v.attrib}
assert xml_ports == {p['name']: p['direction'] for p in ports}, (len(xml_ports), len(ports))
scope = module.find('topscope/scope')
always = scope.findall('always')
assert len(always) == 1
events = always[0].findall('./sentree/senitem')
assert len(events) == 1 and events[0].attrib['edgeType'] == 'POS'
assert events[0].find('varref').attrib['name'] == 'clock'
state = {list(n)[1].attrib['name'] for n in always[0].iter('assigndly')}
assert state == {'RoccBlackBox.acc', 'RoccBlackBox.doResp', 'RoccBlackBox.rocc_cmd_bits_inst_rd_d'}
assigned = {}
for node in scope.findall('contassign'):
    source, dest = list(node)
    assert source.tag == dest.tag == 'varref' and source.attrib['name'] in state
    assigned[dest.attrib['name']] = {'kind': 'positive_edge_state', 'source': source.attrib['name']}
for initial in scope.findall('initial'):
    assignments = list(initial.iter('assign'))
    assert len(assignments) == 1
    source, dest = list(assignments[0])
    assert source.tag == 'const' and dest.tag == 'varref'
    assigned[dest.attrib['name']] = {'kind': 'constant', 'source': source.attrib['name']}
assert collections.Counter(n.tag for n in scope if n.tag not in ['varscope', 'assignalias']) == {
    'always': 1, 'initial': 8, 'contassign': 3}
outputs = [p for p in ports if p['direction'] == 'output']
assert len(assigned) == 11 and all(n in {p['name'] for p in outputs} for n in assigned)
undriven = [p['name'] for p in outputs if p['name'] not in assigned]
# The original example intentionally leaves inactive payload/sideband outputs
# undriven. Preserve those wires; a no-path contract does not give them values.
for name in undriven:
    assert not any(n.attrib.get('name') in [name, 'RoccBlackBox.' + name]
                   for assignment in scope.iter() if assignment.tag in ['assign', 'assigndly', 'contassign']
                   for n in list(assignment)[1:])
source_hash = hashlib.sha256((out / 'RoccBlackBox.v').read_bytes()).hexdigest()
record = {'defname': 'RoccBlackBox', 'source_sha256': source_hash,
          'ports': ports, 'parameters': parameters,
          'outputs': [{'port': p['name'], 'ranges': [{'lo': 0, 'width': p['width'], 'inputs': []}]} for p in outputs]}
(out / 'contract.json').write_text(json.dumps({'schema': 1, 'modules': [record]}, indent=2) + '\n')
header = root / 'sims/firesim/sim/goldengate-circt/include/goldengate/KnownExternalModuleDependencies.h'
old = header.read_text()
start = old.index('R"ggjson(\n') + len('R"ggjson(\n')
end = old.index('\n)ggjson"', start)
catalogue = json.loads(old[start:end])
assert all(m['defname'] != 'RoccBlackBox' for m in catalogue['modules'])
catalogue['modules'].append(record)
new = old[:start] + json.dumps(catalogue, indent=2) + old[end:]
new = new.replace('// Exact preprocessed CVA6 source, ports and parameter types/values.',
                  '// Exact CVA6 and Rocket RoCC sources, ports and parameter types/values.')
header.write_text(new)
verification = {'status': 'passed', 'source_sha256': source_hash, 'ports': len(ports),
                'outputs': len(outputs), 'defined_outputs': assigned,
                'original_undriven_outputs_retained': undriven,
                'all_outputs_have_no_combinational_input_paths': True,
                'scope': 'Exact original inline source and configured parameter signature. XML confirms eight constants and three positive-edge register outputs; undriven wires remain undriven. RTL sensitivity, FAME state timing, and compiler integration are separate checks.'}
(out / 'static-verification.json').write_text(json.dumps(verification, indent=2) + '\n')
print('RoCC source dependency contract:', len(ports), 'ports,', len(outputs), 'outputs;',
      len(assigned), 'defined,', len(undriven), 'original undriven', flush=True)

# A scalar FIRRTL test fixture uses the exact lowered signature and parameters.
fixture = root / 'sims/firesim/sim/goldengate-circt/test/Analysis/Inputs'
fixture.mkdir(exist_ok=True)
(fixture / 'RoccBlackBox.v').write_bytes((out / 'RoccBlackBox.v').read_bytes())
decl = line.strip().replace('!firrtl.reset', '!firrtl.uint<1>')
port_types = ['!firrtl.clock' if p['type'] == 'Clock' else '!firrtl.uint<' + str(p['width']) + '>' for p in ports]
args = ', '.join(('in' if p['direction'] == 'input' else 'out') + f' %p{i}: {t}' for i, (p, t) in enumerate(zip(ports, port_types)))
instance_args = ', '.join(('in' if p['direction'] == 'input' else 'out') + f' {p["name"]}: {t}' for p, t in zip(ports, port_types))
results = ', '.join(f'%e{i}' for i in range(len(ports)))
lines = ['module {', '  firrtl.circuit "Model" {', '    ' + decl,
         '    firrtl.module @Model(' + args + ') {',
         '      ' + results + ' = firrtl.instance core @RoccBlackBox(' + instance_args + ')']
for i, (port, typ) in enumerate(zip(ports, port_types)):
    a, b = (f'%e{i}', f'%p{i}') if port['direction'] == 'input' else (f'%p{i}', f'%e{i}')
    lines.append(f'      firrtl.strictconnect {a}, {b} : {typ}')
lines += ['    }', '  }', '}']
(fixture / 'RoccBlackBox.mlir').write_text('\n'.join(lines) + '\n')
