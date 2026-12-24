from pathlib import Path
import datetime,json,hashlib,re,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-driver';directory=w/'main-vitis-aes';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();run=json.loads((w/'main-vitis-run.json').read_text());assert not run['returncode'] and not run['output_error'] and run['compiler_preserved']
annotations=json.loads((directory/'post-fame-xdc-all.json').read_text());outputs={}
for row in annotations:
 if row.get('class')=='midas.stage.GoldenGateOutputFileAnnotation':
  name='FireSim-generated'+row['fileSuffix'];assert name not in outputs
  p=directory/name;assert p.read_bytes()==row['body'].encode(),name;outputs[name]=sha(p)
assert set(outputs)>={f'FireSim-generated{s}' for s in ['.const.h','.const.vh','.partition.const.h','.peer2peer.const.yaml','.defines.vh','.env.tcl','.firesim_clocking.ipgen.tcl','.ctrl_cdc.ipgen.tcl','.host_mem_cdc.ipgen.tcl']}
for suffix in ['.defines.vh','.env.tcl','.firesim_clocking.ipgen.tcl','.ctrl_cdc.ipgen.tcl','.host_mem_cdc.ipgen.tcl']:
 assert (directory/('FireSim-generated'+suffix)).read_bytes()==(r/'.local/config-matrix/vitis-shim/memory1-stream1'/('source'+suffix)).read_bytes(),suffix
out=[a for a in annotations if a.get('fileSuffix')=='.const.h'];assert len(out)==1;metadata=out[0]['goldengate.fpgaManagedDriverHeader'];body=out[0]['body'];assert metadata['name']=='FireSim' and len(metadata['widgets'])==10 and body.count('registry.add_widget(')==10 and 'new CPUManagedStreamWidget' not in body and 'new FPGAManagedStreamWidget' in body
runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc'
source=directory/'runtime-collateral-check.cpp';source.write_text('''#include <cstddef>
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
static_assert(conf_target.mem_num_channels==1 && conf_target.mem.id_bits==16 && conf_target.mem.addr_bits==34 && conf_target.mem.data_bits==64);
static_assert(!conf_target.cpu_managed.has_value() && conf_target.fpga_managed.has_value());
static_assert(conf_target.fpga_managed->id_bits==4 && conf_target.fpga_managed->addr_bits==22 && conf_target.fpga_managed->data_bits==512);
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
cmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include'),str(source)]
with (w/'main-runtime-check.log').open('w') as log:p=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT)
assert not p.returncode,(w/'main-runtime-check.log').read_text()[-4500:]
proof={'passed':True,'target':run['target'],'compiler_sha256':run['compiler_sha256'],'frontend_sha256':run['frontend_sha256'],'all_output_annotations_match_files':True,'vendor_and_platform_collateral_match_source':True,'runtime_header_typechecked':True,'runtime_widget_count':10,'constructor_registration':metadata['widgets'],'command':cmd,'returncode':p.returncode,'source_sha256':sha(source),'output_sha256':outputs,'completed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat()}
(w/'main-collateral-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Whole Main Vitis output:',len(outputs),'annotated files including env/IP TCL match source;10 actual runtime constructors typecheck.',flush=True)
