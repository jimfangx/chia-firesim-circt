module tb;
logic clock=0; logic reset=1; always #5 clock=~clock;
logic [0:0] s_ctrl_aw_ready;
logic [0:0] s_ctrl_aw_valid;
logic [24:0] s_ctrl_aw_bits_addr;
logic [7:0] s_ctrl_aw_bits_len;
logic [2:0] s_ctrl_aw_bits_size;
logic [1:0] s_ctrl_aw_bits_burst;
logic [0:0] s_ctrl_aw_bits_lock;
logic [3:0] s_ctrl_aw_bits_cache;
logic [2:0] s_ctrl_aw_bits_prot;
logic [3:0] s_ctrl_aw_bits_qos;
logic [3:0] s_ctrl_aw_bits_region;
logic [11:0] s_ctrl_aw_bits_id;
logic [0:0] s_ctrl_aw_bits_user;
logic [0:0] s_ctrl_w_ready;
logic [0:0] s_ctrl_w_valid;
logic [31:0] s_ctrl_w_bits_data;
logic [0:0] s_ctrl_w_bits_last;
logic [11:0] s_ctrl_w_bits_id;
logic [3:0] s_ctrl_w_bits_strb;
logic [0:0] s_ctrl_w_bits_user;
logic [0:0] s_ctrl_b_ready;
logic [0:0] s_ctrl_b_valid;
logic [1:0] s_ctrl_b_bits_resp;
logic [11:0] s_ctrl_b_bits_id;
logic [0:0] s_ctrl_b_bits_user;
logic [0:0] s_ctrl_ar_ready;
logic [0:0] s_ctrl_ar_valid;
logic [24:0] s_ctrl_ar_bits_addr;
logic [7:0] s_ctrl_ar_bits_len;
logic [2:0] s_ctrl_ar_bits_size;
logic [1:0] s_ctrl_ar_bits_burst;
logic [0:0] s_ctrl_ar_bits_lock;
logic [3:0] s_ctrl_ar_bits_cache;
logic [2:0] s_ctrl_ar_bits_prot;
logic [3:0] s_ctrl_ar_bits_qos;
logic [3:0] s_ctrl_ar_bits_region;
logic [11:0] s_ctrl_ar_bits_id;
logic [0:0] s_ctrl_ar_bits_user;
logic [0:0] s_ctrl_r_ready;
logic [0:0] s_ctrl_r_valid;
logic [1:0] s_ctrl_r_bits_resp;
logic [31:0] s_ctrl_r_bits_data;
logic [0:0] s_ctrl_r_bits_last;
logic [11:0] s_ctrl_r_bits_id;
logic [0:0] s_ctrl_r_bits_user;
logic [0:0] s_hPort_reset_ready;
logic [0:0] s_hPort_reset_valid;
logic [0:0] s_hPort_reset_bits;
logic [0:0] s_observe_step_valid;
logic [31:0] s_observe_step_bits;
logic [63:0] s_observe_tCycle;
logic [0:0] s_observe_done;
logic [0:0] s_observe_poke_0;
logic [0:0] s_observe_precise;
PeekPokeReference source_widget(.clock(clock),.reset(reset),.ctrl_aw_ready(s_ctrl_aw_ready),.ctrl_aw_valid(s_ctrl_aw_valid),.ctrl_aw_bits_addr(s_ctrl_aw_bits_addr),.ctrl_aw_bits_len(s_ctrl_aw_bits_len),.ctrl_aw_bits_size(s_ctrl_aw_bits_size),.ctrl_aw_bits_burst(s_ctrl_aw_bits_burst),.ctrl_aw_bits_lock(s_ctrl_aw_bits_lock),.ctrl_aw_bits_cache(s_ctrl_aw_bits_cache),.ctrl_aw_bits_prot(s_ctrl_aw_bits_prot),.ctrl_aw_bits_qos(s_ctrl_aw_bits_qos),.ctrl_aw_bits_region(s_ctrl_aw_bits_region),.ctrl_aw_bits_id(s_ctrl_aw_bits_id),.ctrl_aw_bits_user(s_ctrl_aw_bits_user),.ctrl_w_ready(s_ctrl_w_ready),.ctrl_w_valid(s_ctrl_w_valid),.ctrl_w_bits_data(s_ctrl_w_bits_data),.ctrl_w_bits_last(s_ctrl_w_bits_last),.ctrl_w_bits_id(s_ctrl_w_bits_id),.ctrl_w_bits_strb(s_ctrl_w_bits_strb),.ctrl_w_bits_user(s_ctrl_w_bits_user),.ctrl_b_ready(s_ctrl_b_ready),.ctrl_b_valid(s_ctrl_b_valid),.ctrl_b_bits_resp(s_ctrl_b_bits_resp),.ctrl_b_bits_id(s_ctrl_b_bits_id),.ctrl_b_bits_user(s_ctrl_b_bits_user),.ctrl_ar_ready(s_ctrl_ar_ready),.ctrl_ar_valid(s_ctrl_ar_valid),.ctrl_ar_bits_addr(s_ctrl_ar_bits_addr),.ctrl_ar_bits_len(s_ctrl_ar_bits_len),.ctrl_ar_bits_size(s_ctrl_ar_bits_size),.ctrl_ar_bits_burst(s_ctrl_ar_bits_burst),.ctrl_ar_bits_lock(s_ctrl_ar_bits_lock),.ctrl_ar_bits_cache(s_ctrl_ar_bits_cache),.ctrl_ar_bits_prot(s_ctrl_ar_bits_prot),.ctrl_ar_bits_qos(s_ctrl_ar_bits_qos),.ctrl_ar_bits_region(s_ctrl_ar_bits_region),.ctrl_ar_bits_id(s_ctrl_ar_bits_id),.ctrl_ar_bits_user(s_ctrl_ar_bits_user),.ctrl_r_ready(s_ctrl_r_ready),.ctrl_r_valid(s_ctrl_r_valid),.ctrl_r_bits_resp(s_ctrl_r_bits_resp),.ctrl_r_bits_data(s_ctrl_r_bits_data),.ctrl_r_bits_last(s_ctrl_r_bits_last),.ctrl_r_bits_id(s_ctrl_r_bits_id),.ctrl_r_bits_user(s_ctrl_r_bits_user),.hPort_reset_ready(s_hPort_reset_ready),.hPort_reset_valid(s_hPort_reset_valid),.hPort_reset_bits(s_hPort_reset_bits),.observe_step_valid(s_observe_step_valid),.observe_step_bits(s_observe_step_bits),.observe_tCycle(s_observe_tCycle),.observe_done(s_observe_done),.observe_poke_0(s_observe_poke_0),.observe_precise(s_observe_precise));
wire n_step_ready,n_done,n_precise; wire [63:0] n_cycle;
wire n_reset_valid; wire [0:0] n_reset_bits;
GGPeekPokeCycleEngine native_engine(.clock(clock),.reset(reset),.control_step_valid(s_observe_step_valid),.control_step_bits(s_observe_step_bits),.control_step_ready(n_step_ready),.control_tCycle(n_cycle),.control_done(n_done),.control_precisePeekable(n_precise),.hPort_reset_ready(s_hPort_reset_ready),.hPort_reset_valid(n_reset_valid),.hPort_reset_bits(n_reset_bits),.control_pokes_reset_poke(s_observe_poke_0),.control_pokes_reset_value(s_hPort_reset_bits));
integer checks=0,precise_samples=0,advances=0,pokes=0; logic [63:0] last_cycle=0;
always @(negedge clock) begin
s_hPort_reset_ready = ($urandom % 4 != 0);
#1; if(!reset) begin
if(n_step_ready !== s_observe_done || n_done !== s_observe_done || n_cycle !== s_observe_tCycle || n_precise !== s_observe_precise) $fatal(1,"cycle/status mismatch cycle=%0d native=%0d source=%0d",checks,n_cycle,s_observe_tCycle);
if(n_reset_valid !== s_hPort_reset_valid || n_reset_bits !== s_hPort_reset_bits) $fatal(1,"input reset mismatch");
checks++; precise_samples+=s_observe_precise; advances+=(n_cycle!=last_cycle); last_cycle=n_cycle;
end end
task automatic write_word(input integer address,input logic [31:0] data);
integer watchdog; logic aw_done,w_done; begin
@(negedge clock); s_ctrl_aw_bits_addr=25'(address); s_ctrl_aw_valid=1; s_ctrl_w_bits_data=data; s_ctrl_w_valid=1;
watchdog=0;aw_done=0;w_done=0;
while(!aw_done || !w_done) begin
@(posedge clock); if(s_ctrl_aw_ready && s_ctrl_aw_valid) aw_done=1; if(s_ctrl_w_ready && s_ctrl_w_valid) w_done=1;
@(negedge clock); if(aw_done)s_ctrl_aw_valid=0; if(w_done)s_ctrl_w_valid=0;
watchdog++;if(watchdog>2000)$fatal(1,"MMIO write timeout address=%0d",address); end
while(!s_ctrl_b_valid) begin @(negedge clock);watchdog++;if(watchdog>2000)$fatal(1,"B response timeout");end
if(s_ctrl_b_bits_resp!=0)$fatal(1,"bad B response"); @(posedge clock); @(negedge clock); pokes++; end endtask
integer addresses [1] = '{20};
initial begin
s_ctrl_aw_valid=0;
s_ctrl_aw_bits_addr=0;
s_ctrl_aw_bits_len=0;
s_ctrl_aw_bits_size=0;
s_ctrl_aw_bits_burst=0;
s_ctrl_aw_bits_lock=0;
s_ctrl_aw_bits_cache=0;
s_ctrl_aw_bits_prot=0;
s_ctrl_aw_bits_qos=0;
s_ctrl_aw_bits_region=0;
s_ctrl_aw_bits_id=0;
s_ctrl_aw_bits_user=0;
s_ctrl_w_valid=0;
s_ctrl_w_bits_data=0;
s_ctrl_w_bits_last=0;
s_ctrl_w_bits_id=0;
s_ctrl_w_bits_strb=0;
s_ctrl_w_bits_user=0;
s_ctrl_b_ready=0;
s_ctrl_ar_valid=0;
s_ctrl_ar_bits_addr=0;
s_ctrl_ar_bits_len=0;
s_ctrl_ar_bits_size=0;
s_ctrl_ar_bits_burst=0;
s_ctrl_ar_bits_lock=0;
s_ctrl_ar_bits_cache=0;
s_ctrl_ar_bits_prot=0;
s_ctrl_ar_bits_qos=0;
s_ctrl_ar_bits_region=0;
s_ctrl_ar_bits_id=0;
s_ctrl_ar_bits_user=0;
s_ctrl_r_ready=0;
s_hPort_reset_ready=0;
s_ctrl_aw_bits_size=2;s_ctrl_aw_bits_burst=1;s_ctrl_w_bits_last=1;s_ctrl_w_bits_strb=15;
s_ctrl_ar_bits_size=2;s_ctrl_ar_bits_burst=1;s_ctrl_b_ready=1;s_ctrl_r_ready=1;
repeat(5)@(negedge clock); reset=0;
write_word(20,$urandom);
write_word(12,32'hffffffff);repeat(40)@(negedge clock);
reset=1;repeat(4)@(negedge clock);reset=0;
for(integer transaction=0;transaction<1800;transaction++)begin
if(transaction%7==0 && s_observe_done)write_word(12,$urandom%17);
else write_word(addresses[$urandom%1],$urandom);
if(transaction%191==0)begin @(negedge clock);reset=1;repeat(3)@(negedge clock);reset=0;end
repeat($urandom%5)@(negedge clock); end
repeat(300)@(negedge clock);
if(checks<5000 || advances<50 || precise_samples<1 || pokes<1800)$fatal(1,"insufficient source coverage checks=%0d advances=%0d precise=%0d",checks,advances,precise_samples);
$display("PASS independent source reset-only checks=%0d advances=%0d precise=%0d writes=%0d",checks,advances,precise_samples,pokes);
$finish;end initial begin #1000000;$fatal(1,"watchdog");end endmodule
