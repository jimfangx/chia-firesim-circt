from pathlib import Path
root=Path('/scratch/jfx/fsim-circt');out=Path(__file__).resolve().parent;prior=root/'.local/config-matrix/debug-rob-native-transport-20261122'
s=(root/'.local/config-matrix/debug-rob-native-startup-20261122/raw-start.cpp').read_text();s=s[:s.index('class audited_backend')]
start=s.index('simif_t::simif_t(');end=s.index('static TargetConfig fixture_config',start);s=s[:start]+s[end:]
s=s.replace('class host : public simif_t {','static std::vector<uint32_t> stimulus(unsigned,unsigned,bool);\nclass host : public simif_t {')
s=s.replace('unsigned writes=0,reads=0;bool truncate=false,delay=false;', 'unsigned writes=0,reads=0,nextCycle=0,stimulusTicks=0;bool truncate=false,delay=false,abortPending=false;uint64_t hostLatch=0,targetLatch=0;')
s=s.replace('void write(size_t address,uint32_t value) override {', '''void write(size_t address,uint32_t value) override {
  if(address>=4096){if(address==4104)hostLatch=cycles;else if(address==4116)targetLatch=logical();else throw std::runtime_error("unknown monitor write");return;}
  if(address==12){require(value==1,"production source run loop must STEP exactly one cycle");arm(stimulus(nextCycle,stimulusTicks,false));if(abortPending&&nextCycle==13)release=~uint64_t(0);if(nextCycle%5!=2&&nextCycle%11!=7)++stimulusTicks;++nextCycle;}
''')
s=s.replace('uint32_t read(size_t address) override{return read_word(address/4);}', '''uint32_t read(size_t address) override{if(address>=4096){switch(address){case 4096:return uint32_t(hostLatch);case 4100:return uint32_t(hostLatch>>32);case 4108:return uint32_t(targetLatch);case 4112:return uint32_t(targetLatch>>32);default:throw std::runtime_error("unknown monitor read");}}return read_word(address/4);}''')
s+='\n'+(prior/'test.cpp').read_text().split('static std::vector<uint32_t> stimulus',1)[1].split('int main(',1)[0]
# Restore the declaration text removed by the split above.
s=s.replace('\n(unsigned cycle,unsigned ticks,bool boot=false)', '\nstatic std::vector<uint32_t> stimulus(unsigned cycle,unsigned ticks,bool boot=false)')
s='''#include "bridges/clock.h"
#include "core/widget_registry.h"
#include "core/systematic_scheduler.h"
#include "core/simulation.h"
#include "core/bridge_driver.h"
'''+s
s+='''
static uint64_t sourcePushCalls=0;
extern "C" void __real_debug_rob_push_trace(int,char,char,long long,char,long long,long long,int,char,char,long long,long long,long long*);
extern "C" void __wrap_debug_rob_push_trace(int h,char sw,char hw,long long tag,char valid,long long addr,long long insn,int priv,char exc,char intr,long long cause,long long tval,long long *data){++sourcePushCalls;__real_debug_rob_push_trace(h,sw,hw,tag,valid,addr,insn,priv,exc,intr,cause,tval,data);}
static unsigned expected_push_calls(unsigned cycles){unsigned n=0;for(unsigned c=0;c<cycles;++c)if(c%5!=2&&c%11!=7&&!(c<3||(c>=90&&c<94)||(c>=161&&c<165)))++n;return n;}
std::unique_ptr<simulation_t> create_simulation(simif_t &,widget_registry_t &,const std::vector<std::string> &);
class test_consumer : public bridge_driver_t {
 host &io;peek_poke_t &peek;const std::vector<std::vector<uint32_t>> &expected;bool stop,abortPending,stopped=false;
public:
 static char KIND;unsigned checks=0;
 test_consumer(host &io,peek_poke_t &peek,const std::vector<std::vector<uint32_t>> &expected,bool stop,bool abortPending):bridge_driver_t(io,&KIND),io(io),peek(peek),expected(expected),stop(stop),abortPending(abortPending){}
 void tick() override {
  if(abortPending&&io.nextCycle>=14&&io.edges==13){stopped=true;return;}
  if(io.edges<=checks||!peek.is_done()||!peek.is_precise_peekable())return;
  require(io.edges==checks+1,"production run loop skipped target source horizon");mpz_t data;mpz_init(data);peek.peek("captured",data);std::vector<uint32_t> actual(25,0);size_t count=0;mpz_export(actual.data(),&count,-1,sizeof(uint32_t),0,0,data);mpz_clear(data);require(actual==expected.at(checks),"production driver trace differs from original source oracle");++checks;
  if(stop&&checks==14)stopped=true;
 }
 bool terminate() override{return stopped;}
 int exit_code() override{return 37;}
};
char test_consumer::KIND;
int main(int argc,char **argv){try{
 std::string oracle;bool profile=false,stop=false,abortPending=false,zero=false;for(int i=1;i<argc;++i){std::string a=argv[i];if(a.find("+oracle=")==0)oracle=a.substr(8);profile|=a=="+test-profile";stop|=a=="+test-stop";abortPending|=a=="+test-abort";zero|=a=="+max-cycles=0";}
 std::ifstream file(oracle);require(bool(file),"source oracle missing");std::vector<std::vector<uint32_t>> expected;for(unsigned c=0;c<1000;++c){unsigned n;file>>std::dec>>n;require(n==c,"oracle cycle index");std::vector<uint32_t> row(25);for(auto &word:row)file>>std::hex>>word;require(bool(file),"oracle incomplete");expected.push_back(row);}
 host io(argc,argv);io.abortPending=abortPending;std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;auto *peek=new peek_poke_t(io,PEEKPOKEBRIDGEMODULE_struct{12,16,preciseAddress},0,args,fixture_inputs(),fixture_outputs());registry.add_widget(peek);registry.add_widget(new clockmodule_t(io,CLOCKBRIDGEMODULE_struct{4096,4100,4104,4108,4112,4116},0,args));auto *consumer=new test_consumer(io,*peek,expected,stop,abortPending);registry.add_widget(consumer);
 auto simulation=create_simulation(io,registry,args);auto *scheduler=dynamic_cast<systematic_scheduler_t *>(simulation.get());require(scheduler,"actual scheduler unavailable");unsigned profileChecks=0;if(profile)scheduler->register_task(14,[&](){require(io.edges==14&&consumer->checks==14&&sourcePushCalls==expected_push_calls(14),"profile saw uncommitted source callback");++profileChecks;return uint64_t(10000);});
 int result=simulation->simulation_run();auto edges=io.edges,writes=uint64_t(io.writes),calls=sourcePushCalls;io.idle(100);require(io.edges==edges&&io.writes==writes&&sourcePushCalls==calls,"production final horizon flushed a target edge or source callback");require(result==((stop||abortPending)?37:0),"production source driver lost termination code");require(profileChecks==(profile?1u:0u),"profile task count");
 unsigned want=zero?0:stop?14:abortPending?13:1000;require(io.edges==want&&consumer->checks==want&&io.logical()==want&&sourcePushCalls==expected_push_calls(want),"production final source horizon or original callback count differs");if(zero)require(io.writes==0&&sourcePushCalls==0,"zero-cycle driver published an input or source callback");
 std::printf("{\\"target_edges\\":%llu,\\"original_source_trace_push_callbacks\\":%llu,\\"trace_checks\\":%u,\\"profile_checks\\":%u,\\"exit_code\\":%d,\\"abort_pending\\":%s,\\"zero_run_no_write_or_callback\\":%s,\\"final_horizon_no_edge_or_callback\\":true}\\n",(unsigned long long)io.edges,(unsigned long long)sourcePushCalls,consumer->checks,profileChecks,result,abortPending?"true":"false",zero?"true":"false");return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"DebugROB actual run loop: %s\\n",e.what());return 1;}}
'''
(out/'driver.cpp').write_text(s)
(out/'debug_rob_endpoints.h').write_text((prior/'endpoints.h').read_text().replace('endpoints()','debug_rob_host_endpoints()'))
