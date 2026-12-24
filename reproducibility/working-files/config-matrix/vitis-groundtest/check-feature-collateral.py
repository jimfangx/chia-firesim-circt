from pathlib import Path
import hashlib,json,subprocess,sys,datetime,collections,shlex
r=Path.cwd();workspace=Path(sys.argv[1]).resolve();results=Path(sys.argv[2]).resolve();sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc';cases=[]
for receipt in sorted((results/'rows').glob('*/result.json')):
 row=json.loads(receipt.read_text())
 if row['status']!='compiled':continue
 d=receipt.parent/'candidate'
 for name,h in row['products'].items():assert sha(d/name)==h,name
 for name,h in row['inputs'].items():assert sha(Path(row['input_dir'])/name)==h,name
 ann=json.loads((d/'post-fame-xdc-all.json').read_text());files={}
 for a in ann:
  if a.get('class')=='midas.stage.GoldenGateOutputFileAnnotation':
   name='FireSim-generated'+a['fileSuffix'];assert name not in files;assert (d/name).read_bytes()==a['body'].encode(),name;files[name]=sha(d/name)
 hasMemory=any(a.get('widgetClass')=='midas.models.FASEDMemoryTimingModel' for a in ann)
 extra=['.host_mem_cdc.ipgen.tcl'] if hasMemory else []
 assert set(files)>={f'FireSim-generated{s}' for s in ['.const.h','.const.vh','.partition.const.h','.peer2peer.const.yaml','.defines.vh','.env.tcl','.firesim_clocking.ipgen.tcl','.ctrl_cdc.ipgen.tcl']+extra}
 assert ('FireSim-generated.host_mem_cdc.ipgen.tcl' in files)==hasMemory
 reference=r/'.local/config-matrix/vitis-shim'/('memory'+str(int(hasMemory))+'-stream0')
 for suffix in ['.defines.vh','.env.tcl','.firesim_clocking.ipgen.tcl','.ctrl_cdc.ipgen.tcl']+extra:
  assert (d/('FireSim-generated'+suffix)).read_bytes()==(reference/('source'+suffix)).read_bytes(),suffix
 outputs=[a for a in ann if a.get('fileSuffix')=='.const.h'];assert len(outputs)==1;body=outputs[0]['body'];meta=outputs[0]['goldengate.fpgaManagedDriverHeader'];assert meta['name']=='FireSim';driverless=meta.get('driverlessWidgets',[]);assert driverless==[name for name in meta['widgets'] if name.startswith('GroundTestBridgeModule_')];assert body.count('registry.add_widget(')==len(meta['widgets'])-len(driverless);assert 'new CPUManagedStreamWidget' not in body
 kinds=collections.Counter(a.get('widgetClass') for a in ann if a.get('class')=='firesim.lib.bridgeutils.BridgeIOAnnotation')
 asserts=kinds['midas.widgets.AssertBridgeModule'];counters=kinds['midas.widgets.AutoCounterBridgeModule'];prints=kinds['midas.widgets.PrintBridgeModule']
 assert body.count('new synthesized_assertions_t(')==asserts
 assert body.count('new autocounter_t(')==counters
 assert body.count('registry.add_widget(goldengate_print::make_print_bridge_')==prints
 if row['settings']['asserts']=='WithSynthAsserts':assert asserts>0
 if row['target'].startswith('firechip.chip.FireSimCIRCTInstrumentedRocketConfig') and row['settings']['counter']=='WithAutoCounter':assert counters>0
 if row['target'].endswith('__FeatureChecks'):
  assert kinds['firechip.goldengateimplementations.GroundTestBridgeModule']==1 and asserts>0
  if row['settings']['counter']=='WithAutoCounter':assert counters>0
  if row['settings']['counter']=='WithAutoCounterPrintf':assert prints>0
 # Typecheck the actual runtime SDK and every emitted constructor, including
 # core -> stream engine -> ordinary bridge registration order.
 engine=bool(prints+kinds['firechip.goldengateimplementations.TracerVBridgeModule'])
 assert ('FPGAManagedStreamEngine_0' in meta['widgets'])==engine
 assert ('goldengate.fpgaManagedStreamHeader' in outputs[0])==engine
 if engine:assert body.count('new FPGAManagedStreamWidget(')==1
 else:assert 'FPGAManagedStreamWidget' not in body
 source=workspace/('runtime-'+row['row_id']+'.cpp');source.write_text('''#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "FireSim-generated.const.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "FireSim-generated.const.h"
#undef GET_SUBSTRUCT_CHECKS
#define GET_METASIM_INTERFACE_CONFIG
#include "FireSim-generated.const.h"
static_assert(conf_target.ctrl.id_bits==1 && conf_target.ctrl.addr_bits==12 && conf_target.ctrl.data_bits==32);
static_assert(conf_target.mem_num_channels=='''+str(int(hasMemory))+''' && conf_target.mem.id_bits==16 && conf_target.mem.addr_bits==34 && conf_target.mem.data_bits==64);
static_assert(!conf_target.cpu_managed.has_value());
'''+('''static_assert(conf_target.fpga_managed.has_value());
static_assert(conf_target.fpga_managed->id_bits==4 && conf_target.fpga_managed->addr_bits==22 && conf_target.fpga_managed->data_bits==512);
''' if engine else '''static_assert(!conf_target.fpga_managed.has_value());
''')+'''
void instantiate(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args) {
#define GET_CORE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_CORE_CONSTRUCTOR
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "FireSim-generated.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
}
''')
 dependencies=source.with_suffix('.d')
 cmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dependencies),'-MT','runtime-check','-I'+str(d),'-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include'),str(source)]
 p=subprocess.run(cmd,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True);log=workspace/('runtime-'+row['row_id']+'.log');log.write_text(p.stdout);assert not p.returncode,p.stdout[-4000:]
 deptext=dependencies.read_text().replace('\\\n',' ');headers={str(Path(p).resolve()):sha(Path(p)) for p in shlex.split(deptext.split(':',1)[1])}
 cases.append({'driverless_widgets':driverless,'groundtest_hosts':kinds['firechip.goldengateimplementations.GroundTestBridgeModule'],'memory_present':hasMemory,'stream_engine_present':engine,'runtime_header_sha256':headers,'compiler_binary_sha256':sha('/usr/bin/c++'),'dependency_sha256':sha(dependencies),'receipt':str(receipt),'receipt_sha256':sha(receipt),'compiler_sha256':row['compiler_sha256'],'target':row['target'],'settings':row['settings'],'output_annotations':files,'runtime_constructor_count':len(meta['widgets']),'assertion_hosts':asserts,'csv_hosts':counters,'print_hosts':prints,'command':cmd,'returncode':p.returncode,'source_sha256':sha(source),'log_sha256':sha(log)});print(row['target'],row['settings'],'SDK constructors',len(meta['widgets']),'assert/CSV/print',asserts,counters,prints,flush=True)
proof={'passed':True,'cases':cases,'case_count':len(cases),'scope':'All successful cells in the selected immutable compiler matrix: output annotations equal files, vendor/platform TCL equals original Scala reference, actual runtime constructors typecheck. Empty instrumentation cases are not credited as positive feature coverage.','completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()};(workspace/'collateral-verification.json').write_text(json.dumps(proof,indent=2)+'\n')
