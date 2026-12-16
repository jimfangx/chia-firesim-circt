module DebugROBHostTop(
input trace_clock,wb_clock,pop_clock,
input trace_reset,wb_reset,pop_reset,
input [31:0] trace_hartid,wb_hartid,pop_hartid,
input should_wb,has_wb,wb_valid,
input [63:0] trace_tag,wb_tag,
input [511:0] wb_data,
input in_valid,
input [63:0] in_iaddr,
input [63:0] in_insn,
input [2:0] in_priv,
input in_exception,
input in_interrupt,
input [63:0] in_cause,
input [63:0] in_tval,
input [511:0] in_wdata,
output out_valid,
output [63:0] out_iaddr,
output [63:0] out_insn,
output [2:0] out_priv,
output out_exception,
output out_interrupt,
output [63:0] out_cause,
output [63:0] out_tval,
output [511:0] out_wdata
);
DebugROBPushTrace push_trace(.clock(trace_clock),.reset(trace_reset),.hartid(trace_hartid),.should_wb(should_wb),.has_wb(has_wb),.wb_tag(trace_tag),.trace_valid(in_valid),.trace_iaddr(in_iaddr),.trace_insn(in_insn),.trace_priv(in_priv),.trace_exception(in_exception),.trace_interrupt(in_interrupt),.trace_cause(in_cause),.trace_tval(in_tval),.trace_wdata(in_wdata));
DebugROBPushWb push_wb(.clock(wb_clock),.reset(wb_reset),.hartid(wb_hartid),.valid(wb_valid),.wb_tag(wb_tag),.wb_data(wb_data));
DebugROBPopTrace pop_trace(.clock(pop_clock),.reset(pop_reset),.hartid(pop_hartid),.trace_valid(out_valid),.trace_iaddr(out_iaddr),.trace_insn(out_insn),.trace_priv(out_priv),.trace_exception(out_exception),.trace_interrupt(out_interrupt),.trace_cause(out_cause),.trace_tval(out_tval),.trace_wdata(out_wdata));
endmodule
