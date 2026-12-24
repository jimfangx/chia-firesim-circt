from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-memory';runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc';source=w/'runtime-abi.cpp'
source.write_text('''#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "drivers.combined.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "drivers.combined.h"
#undef GET_SUBSTRUCT_CHECKS
void construct(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args,const TargetConfig &conf_target) {
#define GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "drivers.combined.h"
}
''')
command=['/usr/bin/c++','-std=c++17','-fsyntax-only','-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include'),str(source)]
with (w/'runtime-abi.log').open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'runtime-abi.log').read_text()[-3000:]
sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest();headers=[runtime/'core/config.h',runtime/'core/widget_registry.h',runtime/'core/widget.h',runtime/'core/simif.h',runtime/'core/bridge_driver.h']
headers += [runtime/'bridges'/name for name in ['master.h','clock.h','reset_pulse.h','peek_poke.h','loadmem.h','fased_memory_timing_model.h']]+[bridges/'bridges'/name for name in ['uart.h','blockdev.h','tsibridge.h']]
proof=dict(passed=True,scope='Generated nine-driver fragments type-check against actual runtime bridge, MMIO struct and registry declarations, including actual constructor expressions and ABI static assertions. This does not run those drivers or an FPGA transport.',command=command,source_sha256=sha(source),header_sha256=sha(w/'drivers.combined.h'),runtime_header_sha256={str(p):sha(p) for p in headers},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'runtime-abi-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('Nine allocated driver fragments: actual runtime structs/constructors/registry type-check passed',flush=True)
