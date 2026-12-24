from pathlib import Path
import copy, hashlib, json

root = Path('/scratch/jfx/fsim-circt')
out = Path(__file__).resolve().parent
source = root / '.local/config-matrix/library-rocket-adapter/direct-reset-corrected/input'
original = (source / 'FireSim.fir').read_text()
annotations = json.loads((source / 'FireSim.anno.json').read_text())
start = original.index(':%[') + 3
embedded, used = json.JSONDecoder().raw_decode(original[start:])
assert embedded == annotations and original[start + used] == ']'
target = next(i for i, a in enumerate(annotations) if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel')
initial = annotations[target]['widgetConstructorKey']
assert initial == {'class': 'firesim.lib.bridges.CompleteConfig',
                   'axi4Widths': {'dataBits': 64, 'addrBits': 32, 'idBits': 4},
                   'memoryRegionName': 'MainMemory_0'}
cases = {}
for name, capacity, edge_mode, auto_name, explicit_null in [
        ('none-named', 16, 'none', False, False),
        ('none-auto', 16, 'none', True, False),
        ('null-auto', 16, 'none', True, True),
        ('explicit16-named', 16, 'explicit', False, False),
        ('explicit16-auto', 16, 'explicit', True, False),
        ('none32-named', 32, 'none', False, False),
        ('none32-auto', 32, 'none', True, False),
        ('explicit32-named', 32, 'explicit', False, False),
        ('explicit32-auto', 32, 'explicit', True, False),
        ('some-unbounded', 16, 'unbounded', False, False),
        ('some-flight-one', 16, 'flight-one', False, False),
        ('explicit-flight-one', 16, 'explicit-one', False, False)]:
    key = copy.deepcopy(initial)
    if edge_mode != 'none':
        edge = {'maxReadTransfer': 256, 'maxWriteTransfer': 256,
                'address': [{'base': 0, 'mask': (1 << 32) - 1}]}
        if edge_mode.startswith('explicit'):
            edge.update(idReuse=capacity, maxFlight=1 if edge_mode == 'explicit-one' else capacity)
        elif edge_mode == 'flight-one': edge['maxFlight'] = 1
        key['axi4Edge'] = edge
    elif explicit_null: key['axi4Edge'] = None
    if auto_name:
        key.pop('memoryRegionName')
        if edge_mode.startswith('explicit'): key['memoryRegionName'] = 'FASEDMemoryTimingModel_0'
        elif explicit_null: key['memoryRegionName'] = None
    modified = copy.deepcopy(annotations)
    modified[target]['widgetConstructorKey'] = key
    encoded = json.dumps(modified, indent=2)
    # Keep the complete original target/harness statements byte-for-byte;
    # only the mirrored valid bridge constructor annotation changes.
    fir = original[:start] + encoded + original[start + used:]
    directory = out / 'inputs' / name
    directory.mkdir(parents=True, exist_ok=False)
    (directory / 'FireSim.fir').write_text(fir)
    (directory / 'FireSim.anno.json').write_text(encoded + '\n')
    assert fir[fir.index('\n  extmodule '):] == original[original.index('\n  extmodule '):]
    digest = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
    cases[name] = {'directory': str(directory), 'capacity': capacity, 'constructor': key,
                   'input_sha256': {p.name: digest(p) for p in directory.iterdir()}}
record = {'scope': 'Synthetic direct-bridge fixture; not named Chipyard target coverage. Original target and harness statements retained exactly; only source-valid CompleteConfig optional constructor metadata varies.',
          'source_sha256': {str(source / n): digest(source / n) for n in ['FireSim.fir', 'FireSim.anno.json']},
          'cases': cases, 'equivalent_pairs': [
              ['none-named', 'explicit16-named'], ['none-auto', 'explicit16-auto'],
              ['null-auto', 'explicit16-auto'], ['none32-named', 'explicit32-named'],
              ['none32-auto', 'explicit32-auto'], ['some-unbounded', 'explicit16-named'],
              ['some-flight-one', 'explicit-flight-one']]}
(out / 'inputs.json').write_text(json.dumps(record, indent=2) + '\n')
print('Prepared12 source-valid optional/explicit bridge constructor controls; target statements identical', flush=True)
