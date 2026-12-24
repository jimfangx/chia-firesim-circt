from pathlib import Path
p=Path(__file__).resolve().parent
s=(p/'horizon.cpp').read_text()
s=s.replace('unsigned writes=0,reads=0;', 'unsigned writes=0,reads=0,requestReads=0;')
s=s.replace('auto data=read_word(address/4);','auto data=read_word(address/4);\n  if(address==28)++requestReads;')
s=s.replace('settle=false;size_t horizon', 'settle=false,badPoke=false;size_t horizon')
s=s.replace('settle|=a=="+settle";', 'settle|=a=="+settle";badPoke|=a=="+bad-poke";')
s=s.replace('  io.idle(100);', '''  auto reads=io.reads;
  require(coordinator.settle([](){throw std::runtime_error("cached settle unexpectedly serviced bridges");return false;}),"cached settle failed");
  require(io.reads==reads,"cached settle sampled pins twice");
  if(badPoke)peek.poke(configs[0].response,frames[horizon].q,false);
  io.idle(100);''')
s=s.replace('  std::fflush(stdout);return 0;', '''  std::fflush(stdout);
  const auto requestReads=io.requestReads;
  io.arm(frames[horizon+1].p,frames[horizon].q,false);
  bool released=false;
  require(coordinator.advance_one([&](){if(!released){io.release();released=true;}return true;}),"resume terminated");
  require(io.edges==edges+1&&io.logical()==logical+1&&coordinator.completed_cycles()==credits+1,"resume did not consume exactly one credit");
  require(io.requestReads==requestReads,"resume resampled cached pins");
  std::puts("{\\"cached_settle_no_reads_or_service\\":true,\\"resume_exactly_one_edge_and_credit\\":true,\\"resume_no_duplicate_source_sample\\":true}");
  return 0;''')
(p/'horizon-fixed.cpp').write_text(s)
# Production driver/scheduler test with actual native FAME/PeekPoke transport.
s=s[:s.index('int main(')]
s=s.replace('simif_t::simif_t(const TargetConfig &c):config(c){}\nsimif_t::~simif_t()=default;\nCPUManagedStreamIO &simif_t::get_cpu_managed_stream_io(){std::abort();}\nFPGAManagedStreamIO &simif_t::get_fpga_managed_stream_io(){std::abort();}\nint simif_t::run(simulation_t &){std::abort();}\n','')
s=s.replace('// Unused simif stream/run entry points intentionally reject in this fixture.','// Actual simif and simulation implementations are linked below.')
s=s.replace(' void write(size_t address,uint32_t value) override {', ''' uint64_t hostLatch=0,targetLatch=0,lastReleasedEdge=0;
 void service_capture(){if(lastReleasedEdge!=edges){release();lastReleasedEdge=edges;}}
 void write(size_t address,uint32_t value) override {
  if(address>=4096){if(address==4104)hostLatch=cycles;else if(address==4116)targetLatch=logical()-1;else throw std::runtime_error("unknown monitor write");return;}''')
s=s.replace(' uint32_t read(size_t address) override {', ''' uint32_t read(size_t address) override {
  if(address>=4096){switch(address){case 4096:return uint32_t(hostLatch);case 4100:return uint32_t(hostLatch>>32);case 4108:return uint32_t(targetLatch);case 4112:return uint32_t(targetLatch>>32);default:throw std::runtime_error("unknown monitor read");}}''')
s='''#include "bridges/clock.h"
#include "core/widget_registry.h"
#include "core/systematic_scheduler.h"
#include "core/simulation.h"
#include "core/bridge_driver.h"
'''+s
s+='''
std::unique_ptr<simulation_t> create_simulation(simif_t &,widget_registry_t &,const std::vector<std::string> &);
class test_consumer : public bridge_driver_t {
 host &io;size_t horizon;bool stop,abortPending;bool stopped=false;
public:
 static char KIND;
 test_consumer(host &io,size_t horizon,bool stop,bool abortPending):bridge_driver_t(io,&KIND),io(io),horizon(horizon),stop(stop),abortPending(abortPending){}
 void tick() override {
  io.service_capture();
  if(stop&&!abortPending&&io.edges>=horizon+1){io.wait(4);io.wait(8);stopped=true;}
  // Terminate with the final response published but the deliberately held
  // capture backpressure still blocking this target edge. Never force it out.
  if(abortPending&&io.traceIndex>=horizon&&io.edges==horizon){stopped=true;}
 }
 bool terminate() override{return stopped;}
 int exit_code() override{return 37;}
};
char test_consumer::KIND;
static unsigned image_byte(const std::string &image,unsigned address){std::ifstream f(image,std::ios::binary);f.seekg(address);return uint8_t(f.get());}
int main(int argc,char **argv){
 try{
  std::string path,image;size_t horizon=2315;bool profile=false,stop=false,abortPending=false;
  for(int i=1;i<argc;++i){std::string a=argv[i];if(a.find("+pins=")==0)path=a.substr(6);if(a.find("+spiflash0=")==0)image=a.substr(11);profile|=a=="+test-profile";stop|=a=="+test-stop";abortPending|=a=="+test-abort";}
  std::ifstream file(path);std::vector<frame> frames;frame f;while(file>>f.p>>f.q)frames.push_back(f);require(frames.size()==6601,"source trace incomplete");
  host io(argc,argv);
  io.arm(6,0,true);io.write_word(5,1);io.wait(8);io.write_word(6,0);io.write_word(3,1);io.release();io.wait(4);io.wait(8);
  require(io.read_word(7)==6&&io.edges==1&&io.logical()==1,"fixture bootstrap");
  std::vector<std::string> args(argv,argv+argc);widget_registry_t registry;
  auto configs=spi_flash_host_configs();
  registry.add_widget(new peek_poke_t(io,PEEKPOKEBRIDGEMODULE_struct{12,16,32},0,args,
    peek_poke_t::PortMap{{"reset",{20,1}},{configs[0].response,{24,1}}},
    peek_poke_t::PortMap{{configs[0].request,{28,1}}}));
  // This clock widget reads only observed native counters. It cannot drive
  // FAME, flash or PeekPoke and cannot affect the pass/fail target-edge count.
  registry.add_widget(new clockmodule_t(io,CLOCKBRIDGEMODULE_struct{4096,4100,4104,4108,4112,4116},0,args));
  registry.add_widget(new test_consumer(io,horizon,stop,abortPending));
  auto simulation=create_simulation(io,registry,args);
  auto *scheduler=dynamic_cast<systematic_scheduler_t *>(simulation.get());require(scheduler,"actual scheduler unavailable");
  unsigned profileChecks=0;
  if(profile)scheduler->register_task(horizon,[&](){
    require(io.edges==horizon+1&&io.logical()==horizon+1,"profile task ran at wrong target horizon");
    require(image_byte(image,1048572)==169,"profile saw uncommitted final source write");
    ++profileChecks;return uint64_t(10000);
  });
  io.trace=&frames;io.factoryTestActive=true;
  int result=simulation->simulation_run();io.factoryTestActive=false;
  const auto edges=io.edges,logical=io.logical();const auto writes=io.writes;
  io.idle(100);require(io.edges==edges&&io.logical()==logical&&io.writes==writes,"driver flushed with another target edge or MMIO write");
  if(abortPending){require(result==37&&edges<=horizon+1,"inflight abort did not stop promptly");}
  else {require(image_byte(image,1048572)==169,"driver omitted final paused source write");require(result==(stop?37:0),"driver lost termination exit code");require(io.edges==horizon+1+(profile?1:0),"driver stepped beyond horizon");}
  require(profileChecks==(profile?1:0),"profile task not executed exactly once");
  std::printf("{\\"driver_result\\":%d,\\"actual_target_edges\\":%llu,\\"logical_cycles\\":%llu,\\"profile_checks\\":%u,\\"abort_pending\\":%s,\\"image_byte\\":%u,\\"no_flush_edge_or_write\\":true}\\n",result,(unsigned long long)edges,(unsigned long long)logical,profileChecks,abortPending?"true":"false",image_byte(image,1048572));
  return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"SPI actual run loop: %s\\n",e.what());return 1;}
}
'''
(p/'driver.cpp').write_text(s)
