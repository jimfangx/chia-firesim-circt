#include "VDebugROBHostTop.h"
#include "verilated.h"
#include <array>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <string>
struct trace {
 bool valid=false,exception=false,interrupt=false;
 uint64_t iaddr=0,insn=0,cause=0,tval=0;
 uint8_t priv=0;
 std::array<uint64_t,8> data{};
 bool operator==(const trace &b) const {return valid==b.valid&&exception==b.exception&&interrupt==b.interrupt&&iaddr==b.iaddr&&insn==b.insn&&cause==b.cause&&tval==b.tval&&priv==b.priv&&data==b.data;}
};
struct request {
 trace value;bool reset=false,should_wb=false,has_wb=false,wb_valid=false;
 uint64_t tag=0,wb_tag=0;std::array<uint64_t,8> wb_data{};
 uint32_t trace_hart=0,wb_hart=0,pop_hart=0;
};
static void require(bool ok,const char *msg){if(!ok)throw std::runtime_error(msg);}
static uint64_t mix(uint64_t x){x^=x>>30;x*=0xbf58476d1ce4e5b9ULL;x^=x>>27;x*=0x94d049bb133111ebULL;return x^(x>>31);}
static trace make_trace(unsigned i){trace t;t.valid=true;t.iaddr=mix(i+0x100);t.insn=mix(i+0x200);t.cause=mix(i+0x300);t.tval=mix(i+0x400);t.priv=i&7;t.exception=i&1;t.interrupt=i&2;for(unsigned j=0;j<8;j++)t.data[j]=mix(i*17+j+0x800);return t;}
class fixture {
 std::unique_ptr<VerilatedContext> context;std::unique_ptr<VDebugROBHostTop> dut;
 bool dropFalling=false,truncate=false,maskHart=false;
public:
 unsigned cycles=0,checks=0,stutters=0,phaseChecks=0;
 fixture(int argc,char **argv):context(std::make_unique<VerilatedContext>()){
  context->threads(1);context->commandArgs(argc,argv);dut=std::make_unique<VDebugROBHostTop>(context.get());
  for(int i=1;i<argc;i++){std::string a=argv[i];dropFalling|=a=="+drop-falling";truncate|=a=="+truncate-wdata";maskHart|=a=="+mask-hart";}
  dut->trace_clock=0;dut->wb_clock=0;dut->pop_clock=0;drive({});dut->eval();
 }
 ~fixture(){Verilated::threadContextp(context.get());dut->final();dut.reset();Verilated::threadContextp(nullptr);context.reset();}
 void drive(const request &r){
  dut->trace_reset=r.reset;dut->wb_reset=r.reset;dut->pop_reset=r.reset;
  const auto hartMask=maskHart?0x7fffffffU:0xffffffffU;
  dut->trace_hartid=r.trace_hart&hartMask;dut->wb_hartid=r.wb_hart&hartMask;dut->pop_hartid=r.pop_hart&hartMask;
  dut->should_wb=r.should_wb;dut->has_wb=r.has_wb;dut->wb_valid=r.wb_valid;dut->trace_tag=r.tag;dut->wb_tag=r.wb_tag;
  auto t=r.value;dut->in_valid=t.valid;dut->in_iaddr=t.iaddr;dut->in_insn=t.insn;dut->in_priv=t.priv;dut->in_exception=t.exception;dut->in_interrupt=t.interrupt;dut->in_cause=t.cause;dut->in_tval=t.tval;
  for(unsigned i=0;i<8;i++){dut->in_wdata[2*i]=uint32_t(t.data[i]);dut->in_wdata[2*i+1]=t.data[i]>>32;uint64_t w=(truncate&&i)?0:r.wb_data[i];dut->wb_data[2*i]=uint32_t(w);dut->wb_data[2*i+1]=w>>32;}
 }
 trace sample(){trace t;t.valid=dut->out_valid;t.iaddr=dut->out_iaddr;t.insn=dut->out_insn;t.priv=dut->out_priv;t.exception=dut->out_exception;t.interrupt=dut->out_interrupt;t.cause=dut->out_cause;t.tval=dut->out_tval;for(unsigned i=0;i<8;i++)t.data[i]=uint64_t(dut->out_wdata[2*i])|(uint64_t(dut->out_wdata[2*i+1])<<32);return t;}
 trace cycle(const request &r={}){
  drive(r);dut->trace_clock=1;dut->wb_clock=1;dut->pop_clock=1;dut->eval();auto result=sample();
  for(unsigned i=0;i<7;i++){dut->eval();++stutters;require(sample()==result,"stutter changed registered output");}
  dut->trace_clock=0;dut->wb_clock=0;if(!dropFalling)dut->pop_clock=0;dut->eval();++cycles;context->timeInc(1);
  require(sample()==result,"negedge changed posedge-registered output");++phaseChecks;return result;
 }
 void push_only(const request &r){drive(r);dut->trace_clock=1;dut->wb_clock=0;dut->pop_clock=0;dut->eval();auto before=sample();for(unsigned i=0;i<7;i++){dut->eval();++stutters;require(sample()==before,"push stutter changed output");}dut->trace_clock=0;dut->eval();context->timeInc(1);}
 void expect(const trace &got,const trace &want){++checks;if(!(got==want)){std::fprintf(stderr,"trace mismatch cycle=%u got_valid=%d want_valid=%d got_iaddr=%016llx want_iaddr=%016llx\n",cycles,got.valid,want.valid,(unsigned long long)got.iaddr,(unsigned long long)want.iaddr);throw std::runtime_error("original DebugROB trace differs from expected source contract");}}
 void invalid(const trace &got){++checks;require(!got.valid,"invalid-only trace or blocked head unexpectedly retired");}
};
int main(int argc,char **argv){try{
 fixture f(argc,argv);request reset;reset.reset=true;f.cycle(reset);f.cycle(reset);f.invalid(f.cycle());f.invalid(f.cycle());
 // Invalid traces are dropped even when exception/interrupt flags are set.
 request r;r.value=make_trace(7);r.value.valid=false;f.invalid(f.cycle(r));f.invalid(f.cycle());f.invalid(f.cycle());
 r={};auto a=make_trace(11);r.value=a;f.invalid(f.cycle(r));f.expect(f.cycle(),a);f.invalid(f.cycle());
 // A blocked head prevents a later nonwaiting trace from retiring. All 512
 // writeback bits must be substituted only after the matching late writeback.
 a=make_trace(20);auto b=make_trace(21);r={};r.value=a;r.should_wb=true;r.tag=0xfedcba9876543210ULL;f.invalid(f.cycle(r));r.value=b;r.should_wb=false;f.invalid(f.cycle(r));f.invalid(f.cycle());
 request wb;wb.wb_valid=true;wb.wb_tag=0xfedcba9876543210ULL;wb.wb_data=make_trace(22).data;f.invalid(f.cycle(wb));a.data=wb.wb_data;f.expect(f.cycle(),a);f.expect(f.cycle(),b);f.invalid(f.cycle());
 // Duplicate writeback tags consume their earliest match, retaining the next.
 request w1;w1.wb_valid=true;w1.wb_tag=123;w1.wb_data=make_trace(31).data;auto w2=w1;w2.wb_data=make_trace(32).data;f.invalid(f.cycle(w1));f.invalid(f.cycle(w2));
 r={};r.value=make_trace(33);r.should_wb=true;r.tag=123;f.invalid(f.cycle(r));a=r.value;a.data=w1.wb_data;r.value=make_trace(34);f.expect(f.cycle(r),a);a=r.value;a.data=w2.wb_data;f.expect(f.cycle(),a);f.invalid(f.cycle());
 // An earlier writeback for a different tag must remain available for the
 // next trace after the current head searches past it.
 w1.wb_tag=400;w2.wb_tag=300;f.invalid(f.cycle(w1));f.invalid(f.cycle(w2));r={};r.value=make_trace(40);r.should_wb=true;r.tag=300;f.invalid(f.cycle(r));a=r.value;a.data=w2.wb_data;r.value=make_trace(41);r.tag=400;f.expect(f.cycle(r),a);a=r.value;a.data=w1.wb_data;f.expect(f.cycle(),a);f.invalid(f.cycle());
 // has_wb bypasses replacement; its matching queued WB is not consumed.
 w1.wb_tag=500;f.invalid(f.cycle(w1));r={};r.value=make_trace(50);r.tag=500;r.should_wb=true;r.has_wb=true;f.invalid(f.cycle(r));a=r.value;r.value=make_trace(51);r.has_wb=false;f.expect(f.cycle(r),a);a=r.value;a.data=w1.wb_data;f.expect(f.cycle(),a);f.invalid(f.cycle());
 // Reset gates calls but does not clear queues. WB writes during reset are
 // ignored; the first falling edge following deassertion is also gated.
 r={};r.value=make_trace(60);r.should_wb=true;r.tag=600;f.invalid(f.cycle(r));a=r.value;
 reset.wb_valid=true;reset.wb_tag=600;reset.wb_data=make_trace(61).data;f.invalid(f.cycle(reset));f.invalid(f.cycle(reset));
 w1.wb_tag=600;w1.wb_data=make_trace(62).data;f.invalid(f.cycle(w1));f.invalid(f.cycle());a.data=w1.wb_data;f.expect(f.cycle(),a);f.invalid(f.cycle());
 // Pop outputs are registered unconditionally at posedge, including reset;
 // the last valid popped value remains valid while reset suppresses callbacks.
 r={};r.value=make_trace(70);a=r.value;f.invalid(f.cycle(r));reset={};reset.reset=true;f.expect(f.cycle(reset),a);f.expect(f.cycle(reset),a);f.expect(f.cycle(),a);f.expect(f.cycle(),a);f.invalid(f.cycle());
 // Global queues are indexed by all 32 hart bits, independently of tags.
 r={};r.value=make_trace(80);r.should_wb=true;r.tag=800;f.invalid(f.cycle(r));a=r.value;
 r={};r.value=make_trace(81);r.trace_hart=0x80000000;r.pop_hart=0x80000000;f.invalid(f.cycle(r));request h1;h1.pop_hart=0x80000000;f.expect(f.cycle(h1),r.value);
 w1={};w1.wb_valid=true;w1.wb_tag=800;w1.wb_data=make_trace(82).data;f.invalid(f.cycle(w1));a.data=w1.wb_data;f.expect(f.cycle(),a);f.invalid(f.cycle());
 // Queue size is unbounded in the original C++ source. Hold only the pop
 // clock while pushing 1024 traces; do not replace this with HardDebugROB.
 for(unsigned i=0;i<1024;i++){r={};r.value=make_trace(1000+i);f.push_only(r);}
 f.invalid(f.cycle());for(unsigned i=0;i<1024;i++)f.expect(f.cycle(),make_trace(1000+i));f.invalid(f.cycle());
 std::printf("{\"source_cycles\":%u,\"trace_checks\":%u,\"posedge_only_output_checks\":%u,\"identical_stutters\":%u,\"queued_without_pop\":1024,\"writeback_bits\":512,\"harts\":2,\"reset_retains_queue_and_output\":true,\"first_post_reset_pop_suppressed\":true}\n",f.cycles,f.checks,f.phaseChecks,f.stutters);return 0;
 }catch(const std::exception &e){std::fprintf(stderr,"DebugROB source contract: %s\n",e.what());return 1;}}
