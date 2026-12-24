from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-engine';sourceRoot=r/'sims/firesim/sim/midas/src/main/cc';rows=[]
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def run(cmd,out,name):
 with (out/(name+'.log')).open('w') as log:p=subprocess.run(list(map(str,cmd)),stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,(name,p.returncode,str(out/(name+'.log')))
 return list(map(str,cmd))
for label,depths,p2p in [('page-single','128',False),('page-multiple','65,128,257',False),('p2p-single','3',True),('p2p-multiple','3,5,8',True)]:
 out=w/'headers'/label;out.mkdir(parents=True,exist_ok=True);commands=[]
 commands.append(run([r/'.local/goldengate-circt-tests/goldengate-fpga-managed-stream-engine-test',out,depths,int(p2p)],out,'generate'))
 allocation=json.loads((out/'allocation.json').read_text());reference=r/'.local/config-matrix/fpga-managed-streams/reference-stable'/label/'source.const.h';captures=[]
 for kind,header in [('source',reference),('native',out/'native.const.h')]:
  code='''#include <cstdint>
#include <cstddef>
#include <iostream>
#include <iomanip>
#include <string>
#include <vector>
#define GET_INCLUDES
#include HEADER
#undef GET_INCLUDES
class simif_t {};
static std::vector<FPGAManagedStreams::StreamParameters> captured;
static unsigned capturedIndex=999;
FPGAManagedStreamWidget::FPGAManagedStreamWidget(simif_t&,unsigned index,const std::vector<std::string>&,std::vector<FPGAManagedStreams::StreamParameters>&& parameters){capturedIndex=index;captured=std::move(parameters);}
struct Registry{void add_widget(FPGAManagedStreamWidget *p){delete p;}};
int main(){simif_t simif;std::vector<std::string> args;Registry registry;
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include HEADER
#undef GET_MANAGED_STREAM_CONSTRUCTOR
std::cout<<"{\\"index\\":"<<capturedIndex<<",\\"streams\\":[";bool first=true;
for(const auto&p:captured){if(!first)std::cout<<',';first=false;std::cout<<"["<<std::quoted(p.stream_name)<<","<<p.buffer_capacity<<","<<p.toHostPhysAddrHighAddr<<","<<p.toHostPhysAddrLowAddr<<","<<p.bytesAvailableAddr<<","<<p.bytesConsumedAddr<<","<<p.toHostStreamDoneInitAddr<<","<<p.toHostStreamFlushAddr<<","<<p.toHostStreamFlushDoneAddr<<"]";}
std::cout<<"]}\\n";}
'''.replace('HEADER',json.dumps(str(header)))
  cpp=out/(kind+'.cpp');cpp.write_text(code);commands.append(run(['/usr/bin/c++','-std=c++17','-I',sourceRoot,cpp,'-o',out/(kind+'-header')],out,kind+'-build'))
  commands.append(run([out/(kind+'-header')],out,kind+'-run'));captures.append(json.loads((out/(kind+'-run.log')).read_text()))
 expected=json.loads(json.dumps(captures[0]))
 for stream in expected['streams']:
  for i in range(2,len(stream)):stream[i]=stream[i]-0x1000+allocation['base']
 assert captures[1]==expected,(label,captures,expected)
 assert len(captures[1]['streams'])==allocation['sources']
 row=dict(label=label,passed=True,allocation=allocation,source_header_base=0x1000,source_address_rebase_scope='Compare source-local register offsets under the real allocated native region; source reference0x1000 was an explicit standalone header oracle, not a valid Vitis global allocation.',driver_parameters=captures[1],commands=commands,evidence_sha256={str(p):sha(p) for p in [reference,out/'native.const.h',out/'native.mlir',out/'allocation.json',out/'source-run.log',out/'native-run.log',sourceRoot/'bridges/fpga_managed_stream.h',Path(__file__)]})
 (out/'verification.json').write_text(json.dumps(row,indent=2)+'\n');rows.append(row);print(label,allocation,captures[1],flush=True)
(w/'header-verification.json').write_text(json.dumps(dict(passed=all(x['passed'] for x in rows),rows=rows,scope='Source and native constructors compile and execute using the actual runtime driver header. Every descriptor field and vector order compared; explicit header base rebasing only.',completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
