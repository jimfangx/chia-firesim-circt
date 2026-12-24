from pathlib import Path
import argparse,hashlib,json,re,subprocess
root=Path.cwd();w=root/'.local/config-matrix/multi-fased-headers'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
parser=argparse.ArgumentParser();parser.add_argument('--header',type=Path,required=True);parser.add_argument('--snapshot',type=Path,required=True);parser.add_argument('--source',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();out=args.output;out.mkdir(parents=True,exist_ok=True)
text=args.header.read_text();fragments=re.findall(r'#ifdef GET_BRIDGE_CONSTRUCTOR\s*\nregistry.add_widget\(new FASEDMemoryTimingModel\(.*?#endif // GET_BRIDGE_CONSTRUCTOR',text,re.S)
source=json.loads(args.source.read_text());keys=[r['widgetConstructorKey'] for r in source if r.get('widgetClass')=='midas.models.FASEDMemoryTimingModel'];assert len(fragments)==len(keys)>0
ir=args.snapshot.read_text();catalog=re.search(r'goldengate.controlRegions = \[(.*?)\]',ir,re.S);assert catalog
regions={}
for row in re.findall(r'\{(.*?)\}',catalog[1],re.S):
 name=re.search(r'name = "([^"]+)"',row);start=re.search(r'start = (\d+) : i\d+',row)
 if name and start:regions[name[1]]=int(start[1])
header=out/'fased-only.const.h';header.write_text('\n'.join(fragments)+'\n')
cpp=out/'constructor-test.cpp';cpp.write_text('''#include <cstdint>
#include <iostream>
#include <memory>
#include <string>
#include <utility>
#include <vector>
struct AddressMap { std::vector<std::pair<std::string,uint32_t>> reads,writes; };
struct FASEDMemoryTimingModel {
 AddressMap addresses;unsigned index;std::string statistics;long memorySize;
 FASEDMemoryTimingModel(int,AddressMap a,unsigned i,std::vector<std::string>&,std::string s,long m):addresses(a),index(i),statistics(s),memorySize(m){}
};
struct Registry {
 std::vector<std::unique_ptr<FASEDMemoryTimingModel>> models;
 void add_widget(FASEDMemoryTimingModel *p){models.emplace_back(p);}
};
int main(){Registry registry;int simif=0;std::vector<std::string> args;
#define GET_BRIDGE_CONSTRUCTOR
#include "fased-only.const.h"
#undef GET_BRIDGE_CONSTRUCTOR
 for(auto &model:registry.models){
  std::cout<<"MODEL "<<model->index<<" "<<model->statistics<<" "<<model->memorySize<<"\\n";
  for(auto &row:model->addresses.reads)std::cout<<"R "<<row.first<<" "<<row.second<<"\\n";
  for(auto &row:model->addresses.writes)std::cout<<"W "<<row.first<<" "<<row.second<<"\\n";
 }
}
''')
command=['/usr/bin/c++','-std=c++17','-O2',str(cpp),'-o',str(out/'constructor-test')]
with (out/'compile.log').open('w') as log:subprocess.run(command,stdout=log,stderr=subprocess.STDOUT,check=True)
output=subprocess.run([str(out/'constructor-test')],text=True,capture_output=True,check=True).stdout;(out/'run.log').write_text(output)
# Original LatencyPipe register ABI: 21 readable words and five writable words.
names=['writeLatency','readLatency','writeMaxReqs','readMaxReqs']+[f'writeOutstandingHistogram_{i}' for i in range(5)]+[f'readOutstandingHistogram_{i}' for i in range(5)]+['totalWriteBeats','totalReadBeats','totalWrites','totalReads','relaxFunctionalModel','rrespError','brespError'];writeable=[0,1,2,3,18]
expected=[]
for i,key in enumerate(keys):
 expected.append(f'MODEL {i} memory_stats{i}.csv {1<<key["axi4Widths"]["addrBits"]}')
 base=regions[f'FASEDMemoryTimingModel_{i}'];expected +=[f'R {name} {base+4*j}' for j,name in enumerate(names)];expected +=[f'W {names[j]} {base+4*j}' for j in writeable]
assert output.splitlines()==expected,(output,expected)
record={'passed':True,'models':len(keys),'read_address_entries':21*len(keys),'write_address_entries':5*len(keys),'scope':'Compiled and executed generated constructor fragments using a recording C++ registry with the original argument shape. Checks every emitted readable/writable register address against the live source-validated decoder allocation, and each constructor index/statistics filename/target address size against original BridgeIO constructor order. The recording registry does not simulate the full runtime or FPGA.','compile_command':command,'sha256':{str(p):sha(p) for p in [args.header,args.snapshot,args.source,header,cpp,out/'compile.log',out/'run.log',out/'constructor-test']}}
(out/'verification.json').write_text(json.dumps(record,indent=2)+'\n');print(json.dumps({k:v for k,v in record.items() if k!='sha256'},indent=2))
