from pathlib import Path
from datetime import datetime,timezone
import collections,itertools,json,shutil,subprocess,sys
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent
sys.path.insert(0,str(root/'automation/config_matrix'));import matrix
from verify_blackboxes import audit
load=lambda p:json.loads(Path(p).read_text());D=matrix.digest
inventory=out/'inventory.json';manifest=load(inventory);observer=load(out/'source-observers.json')
assert observer['status']=='passed' and all(D(p)==h for p,h in observer['input_sha256'].items())
proof=root/'.local/config-matrix/hls-external-dependencies-v2-20261122';compiler=load(proof/'compiler.json')
assert D(compiler['path'])==compiler['sha256']
targets=[t['target'] for t in observer['targets']];assert len(targets)==3
base=['python3',str(root/'automation/config_matrix/chipyard_matrix.py'),'run','--inventory',str(inventory),
      '--compiler',compiler['path'],'--output',str(out),'--baseline','--jobs','1','--elaboration-timeout','604800','--compile-timeout','604800','--platform','f2','--platform','vitis']
phases=[{'name':'first6','targets':['chipyard.LargeSPIFlashROMRocketConfig'],'memories':['FRFCFS16GBQuadRank'],'asserts':['WithSynthAsserts'],'planned_cells':6},
        {'name':'all540','targets':targets,'memories':manifest['axes']['memory'],'asserts':['','WithSynthAsserts'],'planned_cells':540}]
pins={str(p):D(p) for p in [Path(__file__),inventory,out/'source-observers.json',proof/'compiler.json']}
record={'status':'running','input_sha256':pins,'phases':phases,'started_utc':datetime.now(timezone.utc).isoformat(),
 'scope':'Three original SPI targets x all15declared memory profiles x three actual counter modes x two assertion modes x F2/Vitis. ManyPeripherals has no original FASED widget: its memory selections are explicitly non-applicable for FASED activation, even though compilation is tested. Real original-clock CS-high observer and source/SDK/resource verification required. Other FireSim axes and platforms remain pending.','full_matrix_complete':False,'all_invocations_finished':False}
def save():
 assert all(D(p)==h for p,h in pins.items());matrix.write_json(out/'launch-v2.json',record)
save()
for phase in phases:
 cmd=base.copy()
 for target in phase['targets']:cmd+=['--target',target]
 for memory in phase['memories']:cmd+=['--axis','memory='+memory]
 for counter in ['','WithAutoCounter','WithAutoCounterPrintf']:cmd+=['--axis','counter='+counter]
 for a in phase['asserts']:cmd+=['--axis','asserts='+a]
 phase['command']=cmd;save()
 with (out/(phase['name']+'-native-v2.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['native_returncode']=r.returncode;save();assert r.returncode==0
 shutil.copy2(out/'summary.json',out/(phase['name']+'-summary-v2.json'))
 cmd=['python3',str(root/'automation/config_matrix/verify_sdk.py'),'--results',str(out),'--output',str(out/'sdk'),'--probe',str(root/'.local/config-matrix/lbp32/header-probe.cc')]
 with (out/(phase['name']+'-sdk-v2.log')).open('w') as log:r=subprocess.run(cmd,cwd=root,stdout=log,stderr=subprocess.STDOUT)
 phase['sdk_returncode']=r.returncode;save();assert r.returncode==0
 rows=[];activation=collections.Counter();expected=set(itertools.product(phase['targets'],['f2','vitis'],phase['memories'],['','WithAutoCounter','WithAutoCounterPrintf'],phase['asserts']));seen=set()
 for f in out.glob('rows/*/result.json'):
  row=load(f);s=row['settings'];key=(row['target'],row['platform'],s['memory'],s['counter'],s['asserts'])
  if key not in expected:continue
  assert key not in seen;seen.add(key);assert row['status']=='compiled'
  src=Path(row['input_dir']);c=f.parent/'candidate';debug=load(c/'post-debug-synthesis-all.json')
  widgets=[a for a in debug if 'widgetClass' in a]
  csv=[e for a in widgets if a['widgetClass']=='midas.widgets.AutoCounterBridgeModule' for e in a['widgetConstructorKey']['eventMetadata'] if 'configmatrix_spi_cs_high_periph_cycles' in e['label']]
  prints=[p for a in widgets if a['widgetClass']=='midas.widgets.PrintBridgeModule' for p in a['widgetConstructorKey']['printPorts'] if 'configmatrix_spi_cs_high_periph_cycles' in p['format']]
  assert len(csv)==int(s['counter']=='WithAutoCounter') and len(prints)==int(s['counter']=='WithAutoCounterPrintf')
  activation['real_csv_cells']+=bool(csv);activation['real_printf_cells']+=bool(prints)
  assertions=sum(len(a['widgetConstructorKey']['assertMessages']) for a in widgets if a['widgetClass']=='midas.widgets.AssertBridgeModule');assert bool(assertions)==bool(s['asserts'])
  activation['real_assertion_cells']+=bool(assertions)
  final_widgets=[a for a in load(c/'post-host-clock-wiring-all.json') if 'widgetClass' in a]
  clocks=[a['clockInfo'] for a in final_widgets if a['widgetClass']=='midas.widgets.AutoCounterBridgeModule' and any('configmatrix_spi_cs_high_periph_cycles' in e['label'] for e in a['widgetConstructorKey']['eventMetadata'])]
  if csv:assert len(clocks)==1 and clocks[0]['multiplier']==1 and clocks[0]['divisor']==2,clocks
  resource=audit(src/'FireSim.fir',src/'FireSim.anno.json',c);assert resource['status']=='passed',resource['errors']
  sdk=load(out/'sdk'/row['row_id']/'result.json');assert sdk['returncode']==0 and sdk['compiler_receipt_sha256']==D(f) and all(D(p)==h for p,h in sdk['input_sha256'].items())
  fase=[a for a in widgets if a['widgetClass']=='midas.models.FASEDMemoryTimingModel'];assert len(fase)==int('ManyPeripherals' not in row['target'])
  rows.append({'row_id':row['row_id'],'target':row['target'],'platform':row['platform'],'settings':s,'counter_clock':clocks,'csv_events':len(csv),'printf_events':len(prints),'assertion_messages':assertions,'FASED_memory_axis_applicable':bool(fase),'resources':resource,'receipt_sha256':D(f)})
 assert seen==expected and len(rows)==phase['planned_cells']
 matrix.write_json(out/(phase['name']+'-verification-v2.json'),{'status':'passed','verified_cells':len(rows),'activation':dict(activation),'rows':rows,'full_matrix_complete':False})
 phase['fully_verified']=True;save();print('Original SPI real CS event phase verified',phase['name'],len(rows),dict(activation),flush=True)
record.update(status='passed',all_invocations_finished=True);save()
