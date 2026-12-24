from pathlib import Path
import json,re,shlex,subprocess,sys
ROOT=Path('/scratch/jfx/fsim-circt');work=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'automation/config_matrix'));import matrix
source=ROOT/'.local/config-matrix/gpio-peekpoke-frontend/source-reference-gpio/source.const.h'
source_text=source.read_text().split('new peek_poke_t(',1)[1].split('));',1)[0]
source_regs={n:int(a)for n,a in re.findall(r'\.(STEP|DONE|PRECISE_PEEKABLE) = (\d+)',source_text)}
source_ports=[(n,int(a),int(c))for n,a,c in re.findall(r'R"ESC\((.*?)\)ESC", peek_poke_t::Port\{\.address = (\d+)ULL,\.chunks = (\d+)',source_text)]
assert len(source_ports)==34 and len(source_regs)==3
records=[];candidates=[]
for receipt in (ROOT/'.local/config-matrix/gpio-native-mmio-platforms-20261120').glob('rows/*/result.json'):
 row=json.loads(receipt.read_text())
 if row['status']=='compiled':candidates.append((receipt.parent/'candidate',row['platform'],row['compiler_sha256'],str(receipt),matrix.digest(receipt)))
p=work/'final-gpio-replays.json'
if p.exists():
 for row in json.loads(p.read_text())['cases']:
  if row['returncode']==0:candidates.append((Path(row['command'][row['command'].index('--output-dir')+1]),row['platform'],row['compiler_sha256'],str(p),matrix.digest(p)))
for directory,platform,compiler,receipt,receipt_sha in candidates:
 products,error=matrix.complete_files(directory,platform);assert not error,error
 header=directory/'FireSim-generated.const.h';body=header.read_text();snippet=body.split('new peek_poke_t(',1)[1].split('));',1)[0]
 regs={n:int(a)for n,a in re.findall(r'\.(STEP|DONE|PRECISE_PEEKABLE) = (\d+)',snippet)}
 base=regs['STEP']-source_regs['STEP'];assert {n:a-base for n,a in regs.items()}==source_regs
 ports=[(n,int(a)-base,int(c))for n,a,c in re.findall(r'\{"([^"]+)", peek_poke_t::Port\{\.address = (\d+)ULL, \.chunks = (\d+)',snippet)]
 assert ports==source_ports,(directory,ports)
 assert body.count('new peek_poke_t(')==1
 tag=matrix.identity([str(directory),compiler])[:16];source_cpp=work/('runtime-'+tag+'.cpp')
 source_cpp.write_text('''#include <cstddef>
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
 dep=source_cpp.with_suffix('.d');log=source_cpp.with_suffix('.log')
 cmd=['/usr/bin/c++','-std=c++17','-fsyntax-only','-MMD','-MF',str(dep),'-MT','runtime-check','-I'+str(directory),
      '-I'+str(ROOT/'sims/firesim/sim/midas/src/main/cc'),'-I'+str(ROOT/'generators/firechip/bridgestubs/src/main/cc'),
      '-I'+str(ROOT/'.conda-env/include'),str(source_cpp)]
 result=subprocess.run(cmd,capture_output=True,text=True);log.write_text(result.stdout+result.stderr);assert result.returncode==0,result.stderr[-2500:]
 deptext=dep.read_text().replace('\\\n',' ');headers={str(Path(p).resolve()):matrix.digest(p)for p in shlex.split(deptext.split(':',1)[1])}
 records.append({'directory':str(directory),'platform':platform,'compiler_sha256':compiler,'receipt':receipt,'receipt_sha256':receipt_sha,
     'command':cmd,'returncode':result.returncode,'source_sha256':matrix.digest(source_cpp),'header_sha256':matrix.digest(header),
     'runtime_header_sha256':headers,'allocation_base':base,'ports':len(ports),'registers':regs,'products':products})
 matrix.write_json(work/'sdk-verification.json',{'passed':True,'scope':'Successful GPIO cells present at the start of this verification; later receipts require another invocation.',
      'source_reference_sha256':matrix.digest(source),'case_count':len(records),'cases':records})
 print('GPIO source port maps / actual SDK',platform,compiler[:12],str(directory),flush=True)
