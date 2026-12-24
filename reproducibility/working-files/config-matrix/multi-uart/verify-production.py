from pathlib import Path
import collections, hashlib, json, re, subprocess, sys
root = Path.cwd(); base = root / '.local/config-matrix'; work = base / 'multi-uart'
sys.path.insert(0, str(root / 'sims/firesim/sim/goldengate-circt/test/Transforms'))
from HostMemoryCrossbarRTLTest import module, ports
def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()
def load(p): return json.loads(Path(p).read_text())
def calls(body, kind):
    return [(m[1], {p: v.strip() for p, v in re.findall(r'\.(\w+)\s*\(\s*([^()]*)\s*\)', m[2])})
            for m in re.finditer(r'\b' + re.escape(kind) + r'\s+(\w+)\s*\((.*?)\);', body, re.S)]
def one_call(body, kind):
    found = calls(body, kind); assert len(found) == 1, (kind, len(found)); return found[0][1]
output = work / 'production-verification.json'
cache = {r['receipt']: r for r in load(output)['rows']} if output.exists() else {}
paths = list((base / 'multi-uart-native/rows').glob('*/result.json')) + list((work / 'instrumented').glob('*/result.json')) + list((work / 'feature-probe-compiles').glob('*/result.json')) + list((work / 'feature-probe-no-uart-compiles').glob('*/result.json'))
compiler_sha = sha(root / '.local/goldengate-circt-tests/goldengate-circt'); rows = []
physical = {'u200':(34,16,16,512,25,1,True,False), 'u250':(34,16,16,512,25,1,True,False),
    'u280':(34,16,16,512,25,1,True,False), 'vcu118':(31,6,4,512,25,2,False,False),
    'f1':(34,16,16,512,25,4,False,True), 'f2':(36,16,16,512,32,1,False,True),
    'corigin':(33,16,16,512,25,1,True,False), 'v80':(35,16,6,512,25,1,False,False),
    'nitefury':(30,16,4,128,25,1,False,False)}
for receipt in sorted(paths):
    d = load(receipt); named = 'status' in d
    assert (d['status'] == 'compiled' if named else d['returncode'] == 0), (receipt, d.get('stderr_tail'))
    assert d['compiler_sha256'] == compiler_sha
    source = Path(d['input_dir'] if named else d['case']['source']); meta = load(source / 'result.json')
    for name, expected in meta['products'].items(): assert sha(source / name) == expected
    if named: assert d['inputs'] == meta['products']
    else: assert sha(source / 'result.json') == d['source_receipt_sha256']
    candidate = receipt.parent / 'candidate'
    for name, expected in d['products'].items(): assert sha(candidate / name) == expected
    instrumentation = None
    if not named:
        annotations = load(source / 'FireSim.anno.json')
        events = [a for a in annotations if a.get('class','').endswith('AutoCounterFirrtlAnnotation') and not a.get('coverGenerated',False)]
        driver = (candidate / 'FireSim-generated.const.h').read_text()
        transcript = (receipt.parent / 'stdout.log').read_text()
        synth = re.search(r'Synthesized (\d+) enabled AutoCounter domains/events', transcript)
        assert synth and 'new synthesized_assertions_t' in driver
        if d['case'].get('explicit_probes'):
            assert len(events) == 6 and '[CIRCT_FEATURE]' in driver
            assert driver.count('std::make_unique<synthesized_prints_t>') == 2
            if d['case']['counter'] == 'WithAutoCounter':
                assert int(synth[1]) == 2 and driver.count('new autocounter_t(') == 2
            else:
                assert int(synth[1]) == 6
                for event in events: assert '[AutoCounter] ' + event['label'] + ':' in driver
        else:
            assert not events and int(synth[1]) == 0
        instrumentation = {'requested_mode':d['case']['counter'],'source_noncover_events':len(events),
            'synthesized_counter_domains_or_events':int(synth[1]),'active_feature_probes':bool(events),
            'ordinary_cover_events_disabled_by_source_defaults':not bool(events)}
    if str(receipt) in cache:
        row = cache[str(receipt)]; assert row['receipt_sha256'] == sha(receipt)
        row['instrumentation'] = instrumentation; rows.append(row); continue
    platform = d['platform'] if named else d['case']['platform']
    original = load(source / 'FireSim.anno.json'); extracted = load(candidate / 'post-bridge-extraction-all.json')
    constructors = lambda xs: collections.Counter(json.dumps((a['widgetClass'], a.get('widgetConstructorKey')), sort_keys=True) for a in xs if 'widgetClass' in a)
    assert not (constructors(original) - constructors(extracted)), 'bridge/clock constructors changed'
    uarts = [a for a in original if a.get('widgetClass') == 'firechip.goldengateimplementations.UARTBridgeModule']
    count = len(uarts); expected_count = (4 if '4Rocket' in meta['target'] else 2) if named else d['case']['uart_count']; assert count == expected_count
    sv = (candidate / 'FireSim-generated.sv').read_text(); clean = re.sub(r'//[^\n]*', '', sv)
    hdr = (candidate / 'FireSim-generated.const.h').read_text()
    constructors = re.findall(r'registry\.add_widget\(new uart_t\(\s*simif,\s*UARTBRIDGEMODULE_struct\{(.*?)\},\s*(\d+),\s*args\s*\)\);', hdr, re.S)
    assert len(constructors) == count
    words = ['out_bits','out_valid','out_ready','in_bits','in_valid','in_ready']; regions = []
    modules = dict(re.findall(r'^module (\w+)\b(.*?)^endmodule', clean, re.M | re.S))
    owners = [name for name, body in modules.items() if calls(body, 'GGUARTMCRFile')]
    if count:
        assert len(owners) == 1; owner = modules[owners[0]]
    else:
        assert not owners and not re.search(r'^module GGUART', clean, re.M)
        owners = [name for name, body in modules.items() if calls(body, 'GGControlWriteDispatch')]
        assert len(owners) == 1; owner = modules[owners[0]]
    writes = one_call(owner, 'GGControlWriteDispatch'); reads = one_call(owner, 'GGControlReadDispatch')
    for i, (members, index) in enumerate(constructors):
        assert int(index) == i
        addresses = {k:int(v) for k,v in re.findall(r'\.(\w+)\s*=\s*(\d+)', members)}
        start = addresses['out_bits']; assert list(addresses) == words
        assert [addresses[w] for w in words] == [start + 4*j for j in range(6)] and start % 32 == 0
        suffix = '_' + str(i) if i else ''
        engine = module(clean, 'GGUARTSerialEngine' + suffix)
        div = uarts[i]['widgetConstructorKey']['div']; width = (div - 1).bit_length()
        if div > 1:
            for counter in ['txBaudCount','rxBaudCount']:
                assert re.search(counter + r'\s*==\s*' + str(width) + r"'h0*" + format(div-1,'x') + r'\b', engine, re.I), (counter, div)
        adapter = one_call(owner, 'GGUARTMCRFile' + suffix); bank = one_call(owner, 'GGUARTMMIOBank' + suffix)
        aw = [int(re.fullmatch(r'slave_(\d+)_aw_valid', n)[1]) for n,v in writes.items() if v == adapter['nasti_aw_valid'] and re.fullmatch(r'slave_(\d+)_aw_valid', n)]
        ar = [int(re.fullmatch(r'slave_(\d+)_ar_valid', n)[1]) for n,v in reads.items() if v == adapter['nasti_ar_valid'] and re.fullmatch(r'slave_(\d+)_ar_valid', n)]
        assert len(aw) == 1 and ar == aw; slave = aw[0]
        for channel, mapping in [('aw',writes),('w',writes),('ar',reads)]:
            for member in ['valid','bits_addr' if channel != 'w' else 'bits_data']:
                assert adapter['nasti_' + channel + '_' + member] == mapping[f'slave_{slave}_{channel}_{member}']
        for j in range(6):
            for group, member in [('read','bits'),('write','valid'),('write','bits')]:
                name = f'mcr_{group}_{j}_{member}'; assert adapter[name] == bank[name], (i, name)
        regions.append({'index':i,'base':start,'size':32,'slave':slave,'source_baud_divisor':div})
    assert len({r['slave'] for r in regions}) == count
    assert len({r['base'] for r in regions}) == count
    mb, mi, ci, cb, ab, channels, qsfp, pcim = physical[platform]
    shim = ports(module(clean, 'F1Shim'))
    for name, expected in {'io_master_aw_bits_addr':('input',ab), 'io_master_aw_bits_id':('input',12),
        'io_pcis_aw_bits_id':('input',ci), 'io_pcis_w_bits_data':('input',cb)}.items(): assert shim[name] == expected
    for i in range(channels):
        assert shim[f'io_slave_{i}_aw_bits_addr'] == ('output',mb) and shim[f'io_slave_{i}_aw_bits_id'] == ('output',mi)
    assert any(p.startswith('io_qsfp') for p in shim) == qsfp and any(p.startswith('io_pcim') for p in shim) == pcim
    for text in [f'.ctrl = AXI4Config{{12, {ab}, 32}}', f'.mem = AXI4Config{{{mi}, {mb}, 64}}',
                 f'.cpu_managed = AXI4Config{{{ci}, 64, {cb}}}', f'.mem_num_channels = {channels},']: assert text in hdr
    memories = [a['widgetConstructorKey'] for a in original if a.get('widgetClass') == 'midas.models.FASEDMemoryTimingModel']
    assert len(memories) == 1; address = memories[0]['axi4Edge']['address']
    allocation = ((max(a['base'] | a['mask'] for a in address) - min(a['base'] for a in address) + 4096) // 4096) * 4096
    assert allocation == 1 << 28
    origins = load(candidate / 'FireSim-generated.memory-origins.json'); binding = origins['binding']
    with (candidate / 'FireSim-generated.sv').open('rb') as f: assert hashlib.sha256(f.read(binding['bytes'])).hexdigest() == binding['sha256']
    probe = work / 'production-probes' / receipt.parent.name; probe.mkdir(parents=True, exist_ok=True)
    decoder = module(clean, 'GGControlAddressDecode'); fields = ports(decoder)
    declarations = ['module tb;'] + [('logic ' if direction == 'input' else 'wire ') +
        (f'[{width-1}:0] ' if width > 1 else '') + name + ('=0;' if direction == 'input' else ';') for name,(direction,width) in fields.items()]
    declarations += ['GGControlAddressDecode dut(' + ','.join(f'.{n}({n})' for n in fields) + ');','initial begin']
    cases = 0
    for region in regions:
        start, slave = region['base'], region['slave']
        for j in range(6):
            declarations.append(f"aw_addr={ab}'d{start+4*j};ar_addr={ab}'d{start+4*j};#1;if(aw_error||ar_error||aw_target!={slave}||ar_target!={slave}||aw_route!={fields['aw_route'][1]}'h{1<<slave:X}||ar_route!={fields['ar_route'][1]}'h{1<<slave:X})$fatal(1,\"wrong UART route\");")
            cases += 1
        for addr in [start - 1, start + 32]:
            if addr >= 0: declarations.append(f"aw_addr={ab}'d{addr};ar_addr={ab}'d{addr};#1;if(aw_route[{slave}]||ar_route[{slave}])$fatal(1,\"UART region overlaps\");"); cases += 1
    declarations += [f'$display("PASS UART decoder cases={cases}");$finish;end','endmodule']
    (probe / 'decoder.sv').write_text(decoder); (probe / 'tb.sv').write_text('\n'.join(declarations))
    commands = [ [str(root / '.conda-env/bin/verilator'), '--binary','--timing','-Wno-fatal','-j','2','--top-module','tb','--Mdir',str(probe/'obj'),str(probe/'decoder.sv'),str(probe/'tb.sv')], [str(probe/'obj/Vtb')],
        ['c++','-std=c++20','-fsyntax-only'] + ['-I'+str(root/n) for n in ['sims/firesim/sim/midas/src/main/cc','generators/firechip/bridgestubs/src/main/cc','.conda-env/riscv-tools/include','.conda-env/include']] + ['-I'+str(candidate),str(base/'lbp32/header-probe.cc')] ]
    if not count: commands = [commands[-1]]
    for index, command in enumerate(commands):
        with (probe / f'command-{index}.log').open('w') as log: subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    rows.append({'receipt':str(receipt),'receipt_sha256':sha(receipt),'source_receipt':str(source/'result.json'),
        'source_receipt_sha256':sha(source/'result.json'),'compiler_sha256':compiler_sha,'platform':platform,'uart_count':count,
        'uart_regions':regions,'guest_allocation_preserved':allocation,'original_bridge_and_clock_constructors_preserved':True,
        'source_baud_divisors_in_actual_serial_hardware_verified':True,'independent_bank_and_axi_dispatch_connections_verified':True,
        'actual_decoder_replay_cases':cases,'actual_cpp_header_valid':True,'physical_platform_geometry_preserved':True,
        'memory_origin_bound_to_final_sv':True,'instrumentation':instrumentation,'commands':commands})
    print(receipt.parent.name,platform,count,'verified',flush=True)
record = {'passed':True,'compiler_sha256':compiler_sha,'verified_rows':len(rows),'rows':rows,
    'selected_runs_complete':len(rows)==60,'full_matrix_complete':False}
output.write_text(json.dumps(record,indent=2)+'\n'); print('verified',len(rows),flush=True)
