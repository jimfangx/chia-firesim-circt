module tb;
logic clock=0,reset=1,fire=1;
wire ref_clock=clock & fire;
logic [2:0] selectedCmd=0;
logic cmdUsesThisBank=0;
logic autoPRE=0;
logic [24:0] cmdRow=0;
logic [6:0] timings_tAL=0;
logic [6:0] timings_tCAS=0;
logic [6:0] timings_tCMD=0;
logic [6:0] timings_tCWD=0;
logic [6:0] timings_tCCD=0;
logic [6:0] timings_tFAW=0;
logic [6:0] timings_tRAS=0;
logic [13:0] timings_tREFI=0;
logic [6:0] timings_tRC=0;
logic [6:0] timings_tRCD=0;
logic [9:0] timings_tRFC=0;
logic [6:0] timings_tRRD=0;
logic [6:0] timings_tRP=0;
logic [6:0] timings_tRTP=0;
logic [6:0] timings_tRTRS=0;
logic [6:0] timings_tWR=0;
logic [6:0] timings_tWTR=0;
wire canCASW;
wire canCASR;
wire canPRE;
wire canACT;
wire state;
wire [24:0] openRow;
GGFASEDBankStateTracker dut(.clock(clock),.reset(reset),.targetFire(fire),.selectedCmd(selectedCmd),.cmdUsesThisBank(cmdUsesThisBank),.autoPRE(autoPRE),.cmdRow(cmdRow),.timings_tAL(timings_tAL),.timings_tCAS(timings_tCAS),.timings_tCMD(timings_tCMD),.timings_tCWD(timings_tCWD),.timings_tCCD(timings_tCCD),.timings_tFAW(timings_tFAW),.timings_tRAS(timings_tRAS),.timings_tREFI(timings_tREFI),.timings_tRC(timings_tRC),.timings_tRCD(timings_tRCD),.timings_tRFC(timings_tRFC),.timings_tRRD(timings_tRRD),.timings_tRP(timings_tRP),.timings_tRTP(timings_tRTP),.timings_tRTRS(timings_tRTRS),.timings_tWR(timings_tWR),.timings_tWTR(timings_tWTR),.canCASW(canCASW),.canCASR(canCASR),.canPRE(canPRE),.canACT(canACT),.state(state),.openRow(openRow));
wire s_canCASW;
wire s_canCASR;
wire s_canPRE;
wire s_canACT;
wire [24:0] s_openRow;
wire s_state;
BankStateTracker sourceDUT(.clock(ref_clock),.reset(reset),.io_timings_tAL(timings_tAL),.io_timings_tCAS(timings_tCAS),.io_timings_tCMD(timings_tCMD),.io_timings_tCWD(timings_tCWD),.io_timings_tCCD(timings_tCCD),.io_timings_tFAW(timings_tFAW),.io_timings_tRAS(timings_tRAS),.io_timings_tREFI(timings_tREFI),.io_timings_tRC(timings_tRC),.io_timings_tRCD(timings_tRCD),.io_timings_tRFC(timings_tRFC),.io_timings_tRRD(timings_tRRD),.io_timings_tRP(timings_tRP),.io_timings_tRTP(timings_tRTP),.io_timings_tRTRS(timings_tRTRS),.io_timings_tWR(timings_tWR),.io_timings_tWTR(timings_tWTR),.io_selectedCmd(selectedCmd),.io_autoPRE(autoPRE),.io_cmdRow(cmdRow),.io_out_canCASW(s_canCASW),.io_out_canCASR(s_canCASR),.io_out_canPRE(s_canPRE),.io_out_canACT(s_canACT),.io_out_openRow(s_openRow),.io_out_state(s_state),.io_cmdUsesThisBank(cmdUsesThisBank));
int cycles=0,acts=0,stalls=0,resets=0,high_rows=0;
int unsigned seed=32'h7153a92b;
function automatic int unsigned rnd();seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;endfunction
task tick;begin #1; if(cycles>0)begin if(canCASW!==s_canCASW)$fatal(1,"bank canCASW cycle=%0d",cycles);if(canCASR!==s_canCASR)$fatal(1,"bank canCASR cycle=%0d",cycles);if(canPRE!==s_canPRE)$fatal(1,"bank canPRE cycle=%0d",cycles);if(canACT!==s_canACT)$fatal(1,"bank canACT cycle=%0d",cycles);if(openRow!==s_openRow)$fatal(1,"bank openRow cycle=%0d",cycles);if(state!==s_state)$fatal(1,"bank state cycle=%0d",cycles); end
acts+=fire&&!reset&&cmdUsesThisBank&&selectedCmd==1;high_rows+=fire&&!reset&&cmdUsesThisBank&&selectedCmd==1&&cmdRow[24];
stalls+=!fire;resets+=fire&&reset;#1;clock=1;#1;clock=0;#1;cycles++;end endtask
initial begin tick();tick();reset=0;
for(int i=0;i<12000;i++)begin
reset=(i%397)==0;fire=(rnd()&3)!=0;cmdUsesThisBank=(rnd()&3)!=0;autoPRE=rnd()&1;cmdRow=rnd();selectedCmd=rnd()%8;
timings_tAL=rnd();
timings_tCAS=rnd();
timings_tCMD=rnd();
timings_tCWD=rnd();
timings_tCCD=rnd();
timings_tFAW=rnd();
timings_tRAS=rnd();
timings_tREFI=rnd();
timings_tRC=rnd();
timings_tRCD=rnd();
timings_tRFC=rnd();
timings_tRRD=rnd();
timings_tRP=rnd();
timings_tRTP=rnd();
timings_tRTRS=rnd();
timings_tWR=rnd();
timings_tWTR=rnd();
#1;
if(cmdUsesThisBank&&!reset)case(selectedCmd)
1:if(!canACT)selectedCmd=0;2:if(!canPRE)selectedCmd=0;
3:if(!canCASW)selectedCmd=0;4:if(!canCASR)selectedCmd=0;endcase
tick();end
if(acts<20||high_rows<10||stalls<100||resets<10)$fatal(1,"bank coverage");
$display("{"cycles":%0d,"acts":%0d,"high_rows":%0d,"stalls":%0d,"resets":%0d}",cycles,acts,high_rows,stalls,resets);
$finish;end endmodule
