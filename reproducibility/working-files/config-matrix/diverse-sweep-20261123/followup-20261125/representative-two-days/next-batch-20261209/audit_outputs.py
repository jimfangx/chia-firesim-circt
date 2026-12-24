"""Audit generated collateral before removing a successful case workspace."""
import json
from pathlib import Path
import re

import matrix
from memory_activation import architecture


def require(condition, message):
    if not condition:
        raise ValueError(message)


def audit_case(row, candidate):
    settings = row['case']['settings']
    check = row['audit']
    products, error = matrix.complete_files(candidate, row['case']['platform'])
    require(not error, error)
    evidence = {'products': products, 'profile': row['effective_profile']}
    rtl = (candidate / 'FireSim-generated.sv').read_text()
    header = (candidate / 'FireSim-generated.const.h').read_text()
    if settings['memory']:
        evidence['fased'] = architecture(rtl, header, settings['memory'],
                                         applicable=bool(check['fased_models']),
                                         expected_models=check['fased_models'])
    anno = json.loads((candidate / 'post-bridge-extraction-all.json').read_text())
    widget_class = 'midas.models.FASEDMemoryTimingModel'
    regions = sorted(a['widgetConstructorKey']['memoryRegionName']
                     for a in anno if a.get('widgetClass') == widget_class)
    require(regions == check['fased_regions'], 'Extracted FASED regions differ from input')
    evidence['fased_regions'] = regions
    if settings['counter'] or settings['asserts'] or settings['prints']:
        debug = json.loads((candidate / 'post-debug-synthesis-all.json').read_text())
        widgets = [(a['widgetClass'], a.get('widgetConstructorKey', {}))
                   for a in debug if a.get('widgetClass')]
        evidence['debug_widgets'] = {
            cls: sum(widget == 'midas.widgets.' + cls for widget, _ in widgets)
            for cls in ('AssertBridgeModule', 'PrintBridgeModule', 'AutoCounterBridgeModule')
        }
        if settings['counter'] == 'WithAutoCounter':
            actual = [event['label'] for cls, key in widgets if cls == 'midas.widgets.AutoCounterBridgeModule'
                      for event in key.get('eventMetadata', [])]
        elif settings['counter'] == 'WithAutoCounterPrintf':
            actual = [m[1] for cls, key in widgets if cls == 'midas.widgets.PrintBridgeModule'
                      for event in key.get('printPorts', [])
                      if (m := re.search(r'\[AutoCounter\] ([^:\n]+):', event.get('format', '')))]
        else:
            actual = []
        labels = check['counter_labels']
        missing = [label for label in labels if not any(
            name == label or name.endswith('_'+label) or re.fullmatch(re.escape(label)+r'_\d+',name)
            for name in actual)]
        require(not missing, f'Missing selected AutoCounter labels: {missing}')
        evidence['counter_labels'] = labels
    if check['ctc_widgets']:
        constructors = re.findall(
            r'new ctc_t\(simif, \*registry.get_stream_engine\(\), CTCBRIDGEMODULE_struct\{\.done = (\d+)\}, 0, args, (\d+), 3072, (\d+), 3072\)', header)
        require(len(constructors) == check['ctc_widgets'], 'CTC driver count or geometry differs')
        for name in ('GGCTCEncoder','GGCTCDecoder','GGCTCTokenQueue10','GGCTCCPUStreamQueue3072','GGCTCMMIOBank'):
            require(re.search(rf'^module {name}\(',rtl,re.M), f'CTC RTL is missing {name}')
        evidence['ctc'] = [dict(zip(('done_mmio','from_cpu','to_cpu'), map(int,fields))) for fields in constructors]
    if check['blockdev_widgets']:
        maps = {}
        for ctor in re.finditer(r'new blockdev_t\(\s+simif,\s*BLOCKDEVBRIDGEMODULE_struct\{(.*?)\},\s*(\d+),', header, re.S):
            index = int(ctor[2])
            regs = {name: int(addr) for name, addr in re.findall(r'\.(\w+) = (\d+)',ctor[1])}
            require(index not in maps and len(regs) == 26, 'BlockDev register catalog differs')
            require(list(regs.values()) == list(range(min(regs.values()),max(regs.values())+4,4)),
                    'BlockDev registers are not consecutive and aligned')
            maps[index] = regs
        count = check['blockdev_widgets']
        require(sorted(maps) == list(range(count)) and len({a for regs in maps.values() for a in regs.values()}) == count*26,
                'BlockDev driver indexes or register ranges overlap')
        for i in maps:
            bank = 'GGBlockDevMMIOBank' + (f'_{i}' if i else '')
            engine = 'GGBlockDevTokenEngine' + (f'_device{i}' if i+1 < count else '')
            require(re.search(rf'^module {bank}\(',rtl,re.M) and
                    re.search(rf'^\s+{engine}\s+BlockDevBridgeModule_{i}\s*\(',rtl,re.M),
                    f'BlockDev bank or engine {i} is missing')
        evidence['blockdev_mmio'] = maps
    if check['nic_widgets']:
        count = check['nic_widgets']
        for i in range(count):
            for direction in ('from', 'to'):
                require(header.count(f'SIMPLENICBRIDGEMODULE_{i}_{direction}_cpu_stream') == 1,
                        f'NIC {i} stream index table is missing {direction} CPU stream')
        if settings['nic_mode'] == 'loopback':
            indexes = re.findall(r'new simplenic_loopback_t\(simif, (\d+), args\)',header)
            require(list(map(int,indexes)) == list(range(count)) and 'new simplenic_t(' not in header,
                    'NIC hardware loopback constructors differ')
            require(re.search(r'^module GGNICLoopbackTokenQueue10\(',rtl,re.M) and
                    re.search(r'^module GGNICMMIOBank\(',rtl,re.M), 'NIC loopback RTL or done bank missing')
            # Golden Gate validates the disabled CPU queue handshake and done
            # register when it emits these specialized driver constructors.
            evidence['nic'] = {'mode': 'loopback', 'driver_indexes': list(map(int,indexes)),
                               'retained_cpu_streams': count*2}
        else:
            pairs = [tuple(map(int,m)) for m in re.findall(
                r'new simplenic_t\(\s*simif,\s*\*registry.get_stream_engine\(\),\s*SIMPLENICBRIDGEMODULE_struct\{[^}]*\},\s*(\d+),\s*args,\s*(\d+),\s*3072,\s*(\d+),\s*3072\s*\)',header)]
            require(sorted(i for i,_,_ in pairs) == list(range(count)) and
                    len({rx for _,rx,_ in pairs}) == len({tx for _,_,tx in pairs}) == count,
                    'NIC indexes or directional streams overlap')
            require('new simplenic_loopback_t(' not in header, 'Normal NIC emitted a loopback constructor')
            evidence['nic'] = {'mode': 'normal', 'driver_and_directional_indexes': pairs}
    if check['debugrob_endpoints']:
        expected = {}
        for endpoint in check['debugrob_endpoints']:
            expected[endpoint['request']] = endpoint['request_width']
            if endpoint['response']:
                expected[endpoint['response']] = endpoint['response_width']
        fields = {port['name']: port['fieldWidth'] for a in anno
                  if a.get('widgetClass') == 'midas.widgets.PeekPokeBridgeModule'
                  for direction in ('peeks', 'pokes') for port in a['widgetConstructorKey'][direction]}
        for name, width in expected.items():
            pattern = rf'"{re.escape(name)}", peek_poke_t::Port\{{\.address = \d+ULL, \.chunks = {(width+31)//32}\}}'
            require(fields.get(name) == width and re.search(pattern,header),
                    f'DebugROB transport field {name} is absent or has wrong width')
        evidence['debugrob_field_widths'] = expected
    if check['host_id_reuse']:
        from HostMemoryCrossbarRTLTest import module, ports
        clean = re.sub(r'//[^\n]*', '', rtl)
        helper = ports(module(clean, 'GGHostXbarIDReuse'))
        top = ports(module(clean, re.findall(r'^module (\w+)',clean,re.M)[-1]))
        for channel in ('aw','ar','b','r'):
            require(helper[f'source_{channel}_bits_id'][1] == 7 and
                    helper[f'sink_{channel}_bits_id'][1] == check['host_id_reuse']['id_bits'] and
                    all(top[f'io_slave_{i}_{channel}_bits_id'][1] == check['host_id_reuse']['physical_id_bits']
                        for i in range(2)), f'VCU118 {channel} ID reuse width differs')
        evidence['host_memory_id_reuse'] = check['host_id_reuse']
    return evidence
