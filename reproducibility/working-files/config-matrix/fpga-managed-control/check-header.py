from pathlib import Path
import datetime,hashlib,json,subprocess
r=Path.cwd();w=r/'.local/config-matrix/fpga-managed-control';production=json.loads((w/'production.json').read_text());assert production['passed']
oracle=w/'allocation-cases/production-rocket-print';assert json.loads((oracle/'result.json').read_text())['passed']
template=r'''#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
namespace FPGAManagedStreams {
struct StreamParameters {
 std::string name;uint32_t capacity;std::vector<uint64_t> address;
 StreamParameters(std::string n,uint32_t c,uint64_t a,uint64_t b,uint64_t d,uint64_t e,uint64_t f,uint64_t g,uint64_t h):name(n),capacity(c),address{a,b,d,e,f,g,h}{}
};
}
struct FPGAManagedStreamWidget {
 FPGAManagedStreamWidget(int simif,unsigned index,const std::vector<std::string>& args,std::vector<FPGAManagedStreams::StreamParameters> sources) {
  std::cout<<"index\t"<<index<<'\n';
  for(auto s:sources){std::cout<<s.name<<'\t'<<s.capacity;for(auto a:s.address)std::cout<<'\t'<<a;std::cout<<'\n';}
 }
};
struct Registry {void add_widget(FPGAManagedStreamWidget *widget){delete widget;}};
int main(){int simif=0;Registry registry;std::vector<std::string> args;
#define GET_MANAGED_STREAM_CONSTRUCTOR
#include "HEADER"
}
'''
outputs=[];rows=[]
for label,header in [('native',w/'production.engine.const.h'),('source',oracle/'source-engine.const.h')]:
 source=w/(label+'-header-check.cpp');source.write_text(template.replace('HEADER',str(header)));binary=w/(label+'-header-check')
 command=['/usr/bin/c++','-std=c++17',str(source),'-o',str(binary)]
 with (w/(label+'-header-build.log')).open('w') as log:p=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
 assert p.returncode==0,label
 p=subprocess.run([str(binary)],capture_output=True,text=True);assert p.returncode==0,p.stderr;outputs.append(p.stdout);(w/(label+'-driver-records.tsv')).write_text(p.stdout)
 rows.append(dict(label=label,command=command,header_sha256=hashlib.sha256(header.read_bytes()).hexdigest(),binary_sha256=hashlib.sha256(binary.read_bytes()).hexdigest()))
assert outputs[0]==outputs[1],outputs
records=outputs[0].splitlines();assert records[0]=='index\t0';assert len(records)-1==production['sources']
region=next(x for x in production['regions'] if x['name']=='FPGAManagedStreamEngine_0');assert region['start']!=0
for i,row in enumerate(records[1:]):
 fields=row.split('\t');assert len(fields)==9
 assert [int(x) for x in fields[2:]]==[region['start']+4*(7*i+j) for j in range(7)]
proof=dict(passed=True,scope='Compile and execute original Scala and native engine header constructors against a minimal recording driver API; compare widget index, ordered names, rounded capacities and all seven globally allocated register addresses per stream. This verifies constructor data and C++ syntax, not runtime transport behavior.',sources=production['sources'],register_addresses=7*production['sources'],global_engine_region=region,rows=rows,records=records,producer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
(w/'header-verification.json').write_text(json.dumps(proof,indent=2)+'\n');print('allocated headers agree',len(records)-1,'streams',7*(len(records)-1),'register addresses',flush=True)
