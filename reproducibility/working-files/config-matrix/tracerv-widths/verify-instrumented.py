from pathlib import Path
import json,hashlib,collections
r=Path.cwd();base=r/'.local/config-matrix';w=base/'tracerv-widths';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest();current=sha(r/'.local/config-matrix/tracerv-instrumented/compiler/goldengate-circt-d90fd63488d822ad209ac96ab38aa7b2052a4d4939da347a75869533f18d90d3');original={}
for p in (base/'tracerv-native/rows').glob('*/result.json'):
 j=json.loads(p.read_text())
 if j['compiler_sha256']==current and j['status']=='compiled':original[j['target']]=Path(j['input_dir'])
keys=lambda a,kind:[x.get('widgetConstructorKey') for x in a if x.get('widgetClass')==kind]
rows=[]
for p in (base/'tracerv-instrumented/rows').glob('*/result.json'):
 j=json.loads(p.read_text());assert j['compiler_sha256']==current
 assert j['status']=='compiled',(p,j['stderr_tail'][-1200:])
 inputs=Path(j['input_dir']);a=json.loads((inputs/'FireSim.anno.json').read_text());target=j['target'].removeprefix('instrumented.');b=json.loads((original[target]/'FireSim.anno.json').read_text())
 for name,h in j['inputs'].items():assert sha(inputs/name)==h
 classes=['midas.models.FASEDMemoryTimingModel','midas.widgets.ClockBridgeModule','firechip.goldengateimplementations.TracerVBridgeModule','firechip.goldengateimplementations.UARTBridgeModule','firechip.goldengateimplementations.TSIBridgeModule','firechip.goldengateimplementations.BlockDevBridgeModule','firechip.goldengateimplementations.SimpleNICBridgeModule']
 for cls in classes:assert keys(a,cls)==keys(b,cls),(p,cls)
 d=p.parent/'candidate'
 for name,h in j['products'].items():assert sha(d/name)==h
 header=(d/'FireSim-generated.const.h').read_text();sv=(d/'FireSim-generated.sv').read_text();assert '[CIRCT_FEATURE]' in header and 'new synthesized_assertions_t(' in header and 'std::make_unique<synthesized_prints_t>' in header and 'GGPrintBridgePayload' in sv
 csv=header.count('new autocounter_t(')
 if j['settings']['counter']=='WithAutoCounter':assert csv>0 and 'feature_domain0_cycles' in header
 else:assert j['settings']['counter']=='WithAutoCounterPrintf' and csv==0 and '[AutoCounter] feature_domain0_cycles:' in header
 rows.append({'receipt':str(p),'base_target':target,'platform':j['platform'],'profile':j['profile'],'original_input':str(original[target]),'original_target_constructor_keys_and_clocks_preserved':True,'actual_csv_widgets':csv,'actual_print_and_assert_hardware':True,'source_sha256':sha(p)})
result={'compiler_sha256':current,'verified_rows':len(rows),'scope':'Explicit observability compositions, separately scoped from named targets; original FASED/traces/clocks/peripheral constructor keys match the corresponding unmodified target.','rows':rows};(w/'instrumented-verification.json').write_text(json.dumps(result,indent=2)+'\n');print('Actual CSV/printf, print and assert hardware verified:',len(rows))
