from pathlib import Path
import datetime,hashlib,json,shutil,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-shell';runtime=r/'sims/firesim/sim/midas/src/main/cc';bridges=r/'generators/firechip/bridgestubs/src/main/cc';sha=lambda p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert json.loads((w/'official-runs.json').read_text())['vitis-streams']['returncode']==0
inputs=[w/'official-vitis-banks.engine.const.h',w/'official-vitis-memory.drivers.h',w/'official-vitis-streams.print.const.h',w/'official-vitis-streams.trace.const.h']
(w/'drivers.all.h').write_text(''.join(p.read_text() for p in inputs));shutil.copy2(w/'official-vitis-streams.decoders.h',w/'print-bridge-decoders.h')
source=w/'runtime-all-abi.cpp';source.write_text('''#include <cstddef>
#include <cstdint>
#include "core/config.h"
#include "core/widget_registry.h"
#define GET_INCLUDES
#include "drivers.all.h"
#undef GET_INCLUDES
#define GET_SUBSTRUCT_CHECKS
#include "drivers.all.h"
#undef GET_SUBSTRUCT_CHECKS
void construct(widget_registry_t &registry,simif_t &simif,const std::vector<std::string> &args,const TargetConfig &conf_target) {
#define GET_MANAGED_STREAM_CONSTRUCTOR
#define GET_CORE_CONSTRUCTOR
#define GET_BRIDGE_CONSTRUCTOR
#include "drivers.all.h"
}
''')
command=['/usr/bin/c++','-std=c++17','-fsyntax-only','-I'+str(runtime),'-I'+str(bridges),'-I'+str(r/'.conda-env/include'),str(source)]
with (w/'runtime-all-abi.log').open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
assert p.returncode==0,(w/'runtime-all-abi.log').read_text()[-4000:]
headers=[runtime/'core'/name for name in ['config.h','widget_registry.h','widget.h','simif.h','bridge_driver.h','stream_engine.h']]+[runtime/'bridges'/name for name in ['master.h','clock.h','reset_pulse.h','peek_poke.h','loadmem.h','fased_memory_timing_model.h','fpga_managed_stream.h','synthesized_prints.h']]+[bridges/'bridges'/name for name in ['uart.h','blockdev.h','tsibridge.h','tracerv.h']]
proof=dict(passed=True,scope='All twelve widget kinds type-check together against actual runtime structs, constructor expressions and widget_registry_t. The validated stream engine precedes stream consumers and LoadMem precedes TSI. This is compilation of declarations/constructor expressions, not execution of drivers or a completed platform/compiler registry.',widget_kinds=12,command=command,source_sha256=sha(source),header_sha256=sha(w/'drivers.all.h'),input_sha256={str(p):sha(p) for p in inputs+[w/'official-vitis-streams.decoders.h']},runtime_header_sha256={str(p):sha(p) for p in headers},completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat());(w/'runtime-all-abi-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('All twelve widget kinds: actual runtime structs/constructors/registry type-check passed',flush=True)
