from pathlib import Path
src=Path('.local/config-matrix/multi-uart/verify-production.py').read_text()
s=src.replace("work = base / 'multi-uart'","work = base / 'multi-tsi'")
s=s.replace("paths = list((base / 'multi-uart-native/rows').glob('*/result.json')) + list((work / 'instrumented').glob('*/result.json')) + list((work / 'feature-probe-compiles').glob('*/result.json')) + list((work / 'feature-probe-no-uart-compiles').glob('*/result.json'))", "paths = list((work / 'initial-native/rows').glob('*/result.json')) + list((work / 'feature-probe-compiles').glob('*/result.json'))")
s=s.replace('UART','TSI').replace('uart','tsi')
s=s.replace("firechip.goldengateimplementations.TSIBridgeModule'", "firechip.goldengateimplementations.TSIBridgeModule'")
a=s.index('    constructors = re.findall(');b=s.index('    assert len(constructors) == count',a)
s=s[:a]+'''    constructors = re.findall(r'registry\\.add_widget\\(new tsibridge_t\\(\\s*simif,\\s*registry\\.get_widget<loadmem_t>\\(\\),\\s*TSIBRIDGEMODULE_struct\\{(.*?)\\},\\s*(\\d+),\\s*args,\\s*true,\\s*(-?\\d+)ULL\\s*\\)\\);', hdr, re.S)
'''+s[b:]
s=s.replace("words = ['out_bits','out_valid','out_ready','in_bits','in_valid','in_ready']", "words = ['in_bits','in_valid','in_ready','out_bits','out_valid','out_ready','step_size','done','start']")
s=s.replace('for i, (members, index) in enumerate(constructors):','for i, (members, index, offset) in enumerate(constructors):\n        assert int(offset) == -(1<<31)\n        assert tsis[i][\'widgetConstructorKey\'][\'memoryRegionNameOpt\'] == \'MainMemory_0\'')
s=s.replace("start = addresses['out_bits']", "start = addresses['in_bits']").replace('range(6)', 'range(9)').replace('start % 32', 'start % 64')
a=s.index("        engine = module(clean,");b=s.index("        adapter = one_call",a)
s=s[:a]+'''        assert 'GGTSITokenEngine' + suffix in modules
        assert 'GGTSIWordQueue16' + suffix in modules
'''+s[b:]
s=s.replace("{'index':i,'base':start,'size':32,'slave':slave,'source_baud_divisor':div}", "{'index':i,'base':start,'size':64,'slave':slave,'memory_offset':int(offset)}")
s=s.replace('start + 32','start + 64')
s=s.replace("'source_baud_divisors_in_actual_serial_hardware_verified':True,", "'independent_token_engines_and_word_queues_verified':True,")
s=s.replace("len(rows)==60", "len(rows)==44")
Path('.local/config-matrix/multi-tsi/verify-production.py').write_text(s)
s=Path('.local/config-matrix/multi-uart/verify-response-wiring.py').read_text().replace('multi-uart','multi-tsi').replace('UART','TSI').replace('uart','tsi').replace("assert proof['selected_runs_complete']", "assert proof['passed']").replace('assert len(rows)==168', "assert len(rows)==sum(r['tsi_count'] for r in proof['rows'])")
Path('.local/config-matrix/multi-tsi/verify-response-wiring.py').write_text(s)
