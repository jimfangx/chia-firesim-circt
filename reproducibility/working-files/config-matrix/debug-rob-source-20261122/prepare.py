from pathlib import Path
p=Path(__file__).resolve().parent
fields=[('valid',1),('iaddr',64),('insn',64),('priv',3),('exception',1),('interrupt',1),('cause',64),('tval',64),('wdata',512)]
ports=['input trace_clock,wb_clock,pop_clock','input trace_reset,wb_reset,pop_reset','input [31:0] trace_hartid,wb_hartid,pop_hartid','input should_wb,has_wb,wb_valid','input [63:0] trace_tag,wb_tag','input [511:0] wb_data']
for direction,prefix in [('input','in'),('output','out')]:
 for n,w in fields:ports.append(f'{direction} '+(f'[{w-1}:0] ' if w>1 else '')+f'{prefix}_{n}')
text='module DebugROBHostTop(\n'+',\n'.join(ports)+'\n);\n'
text+='DebugROBPushTrace push_trace(.clock(trace_clock),.reset(trace_reset),.hartid(trace_hartid),.should_wb(should_wb),.has_wb(has_wb),.wb_tag(trace_tag),'+','.join(f'.trace_{n}(in_{n})' for n,w in fields)+');\n'
text+='DebugROBPushWb push_wb(.clock(wb_clock),.reset(wb_reset),.hartid(wb_hartid),.valid(wb_valid),.wb_tag(wb_tag),.wb_data(wb_data));\n'
text+='DebugROBPopTrace pop_trace(.clock(pop_clock),.reset(pop_reset),.hartid(pop_hartid),'+','.join(f'.trace_{n}(out_{n})' for n,w in fields)+');\nendmodule\n'
(p/'DebugROBHostTop.sv').write_text(text)
