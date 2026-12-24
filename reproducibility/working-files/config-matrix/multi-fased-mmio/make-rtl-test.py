from pathlib import Path
p=Path('sims/firesim/sim/goldengate-circt/test/Transforms/MultiFASEDTimingRTLTest.py');s=p.read_text().replace('MultiFASEDTiming','MultiFASEDMMIO').replace('original LatencyPipe models with native timing helpers','original Widget MMIO and LatencyPipe with native per-model control/timing')
s=s.replace('large_latencies=0;', 'large_latencies=0,mmio_writes=0,mmio_reads=0,invalid_reads=0,invalid_write_waits=0,paused_writes=0,zero_strobe_writes=0,wide_program_words=0,host_error_captures=0;')
s=s.replace("f'int hr_{i}=0,", "f'logic [31:0] expected_{i}[21];int maxR_{i},maxW_{i};logic[31:0] latR_{i},latW_{i};bit wa_{i}=0,wd_{i}=0,wc_{i}=0,wactive_{i}=0,rpending_{i}=0,ractive_{i}=0;int wt_{i}=0,rt_{i}=0,ww_{i}=0,rw_{i}=0;logic[31:0] wv_{i}=0;logic[11:0] wi_{i}=0,ri_{i}=0;',f'int hr_{i}=0,")
s=s.replace("lines+=['initial begin','for(int cycle=0;cycle<24000;cycle++)begin']", """lines+=['initial begin']
    for i in range(count):
        cap=min(base,[1,1,10,17,33,2,8,16][i%8])
        lines += [f'for(int word=0;word<21;word++)expected_{i}[word]=0;expected_{i}[0]=30;expected_{i}[1]=30;expected_{i}[2]={cap};expected_{i}[3]={cap};']
    lines+=['for(int cycle=0;cycle<24000;cycle++)begin','reset=cycle<4||(cycle>=16000&&cycle<16004);']""")
# Replace direct programming inputs with the independent MMIO shadow values.
for old,new in [('s_readMax_','maxR_'),('s_writeMax_','maxW_'),('s_readLatency_','latR_'),('s_writeLatency_','latW_')]:s=s.replace(old,new)
a=s.index("f'maxR_{i}=");z=s.index("f's_requests_{i}_ar_valid",a)
s=s[:a]+"f'maxR_{i}=expected_{i}[3]&{(1<<cap.bit_length())-1};maxW_{i}=expected_{i}[2]&{(1<<cap.bit_length())-1};latR_{i}=expected_{i}[1];latW_{i}=expected_{i}[0];',"+s[z:]
s=s.replace("lines+=['#1;']", """        lines += mmio_setup(i,cap)
    lines+=['#1;']""",1)
s=s.replace("guard=f's_egressReq_{m[1]}_{m[2]}_valid&&' if m else ''", """guard=f's_egressReq_{m[1]}_{m[2]}_valid&&' if m else ''
        ctrl=re.fullmatch(r'ctrl_(\\d+)_(r|b)_bits_.*',n)
        if ctrl:guard=f's_ctrl_{ctrl[1]}_{ctrl[2]}_valid&&'""")
# Shadow histogram/event state is sampled before the transaction scoreboards advance.
needle="f'if(s_fire_{i})begin',f'if(s_requests_{i}_ar_valid"
assert needle in s
s=s.replace(needle,"f'if(s_fire_{i})begin',*mmio_model_sample(i),f'if(s_requests_{i}_ar_valid",1)
# MMIO shadow checks precede updates; host state updates after old-latency deadline sampling.
needle="        if i:lines.append(f'if(s_fire_0"
s=s.replace(needle,"        lines += mmio_host_sample(i,cap)\n"+needle,1)
s=s.replace("'if(independent==0||", "'if(mmio_writes==0||mmio_reads==0||invalid_reads==0||invalid_write_waits==0||paused_writes==0||zero_strobe_writes==0||wide_program_words==0||host_error_captures==0)$fatal(1,\"missing MMIO coverage\");','if(independent==0||",1)
s=s.replace('large_latencies=%0d",comparison_cycles','large_latencies=%0d mmio_writes=%0d mmio_reads=%0d invalid_reads=%0d invalid_write_waits=%0d paused_writes=%0d zero_strobe_writes=%0d wide_program_words=%0d host_error_captures=%0d",comparison_cycles').replace('zero_latencies,large_latencies);$finish','zero_latencies,large_latencies,mmio_writes,mmio_reads,invalid_reads,invalid_write_waits,paused_writes,zero_strobe_writes,wide_program_words,host_error_captures);$finish')
# Assertions for nonnegative latencies still apply to timing; periodic zero/large
# values are programmed through actual host writes in the setup function below.
s=s.replace("'independent_request_order_pairing_and_deadline_scoreboard':True", "'independent_request_order_pairing_and_deadline_scoreboard':True,'independent_full_word_MMIO_counter_histogram_and_error_scoreboard':True")
s=s.replace("'scope':'Complete original TimingModel/SplitTransactionModel/LatencyPipe/AXI4Releaser with assertions; explicit model request and functional-egress cuts, not complete FASED. Native helper bodies are extracted after all eight production timing stages; wrapper feedback is independently checked in the native unit and original-target probes.'", "'scope':'Complete original Widget.attachIO/MCRFile and TimingModel/SplitTransactionModel/LatencyPipe/AXI4Releaser. Functional host responses and targetFire are explicit cuts. Six native bank helpers and MCRFile are extracted from the production attachment stages; aggregate lane routing, statistics observation and catalog binding are checked independently. Legal programmable words and invalid indices are exercised; read-only writes are excluded from this source comparison.'")
helpers=r'''
def mmio_setup(i,cap):
    mask=(1<<cap.bit_length())-1
    return [f'if(reset)begin wa_{i}=0;wd_{i}=0;wc_{i}=0;wactive_{i}=0;ractive_{i}=0;rpending_{i}=0;end',
      f'if(!reset&&!wactive_{i})begin int choice;wactive_{i}=1;choice=wt_{i}%7;ww_{i}=choice<4?choice:choice==4?18:choice==5?32:35;wi_{i}=(wt_{i}*19+{i}+1)&4095;wv_{i}=rnd();if((ww_{i}&31)<2)wv_{i}=(wt_{i}%29==0&&s_cycle_{i}>1)?0:(cycle>=7950&&cycle<7955)?32\'hfffffff0:1+(wt_{i}%37);if((ww_{i}&31)==2||(ww_{i}&31)==3)wv_{i}=(wv_{i}&~32\'d{mask})|((wt_{i}%9==0)?0:(wt_{i}%7==0)?1:{cap});if(cycle>=15950&&cycle<15980)ww_{i}=31;end',
      f's_ctrl_{i}_aw_valid=!reset&&wactive_{i}&&!wa_{i}&&rnd()%4!=0;s_ctrl_{i}_w_valid=!reset&&wactive_{i}&&!wd_{i}&&rnd()%4!=0;s_ctrl_{i}_b_ready=!reset&&rnd()%5!=0;',
      f's_ctrl_{i}_aw_bits_addr=(32\'h4a531480|((ww_{i}&31)<<2));s_ctrl_{i}_aw_bits_id=wi_{i};s_ctrl_{i}_aw_bits_len=0;s_ctrl_{i}_aw_bits_burst=1;s_ctrl_{i}_aw_bits_size=2;s_ctrl_{i}_w_bits_data=wv_{i};s_ctrl_{i}_w_bits_strb=wt_{i}%16;s_ctrl_{i}_w_bits_last=1;',
      f'if(!reset&&!ractive_{i})begin ractive_{i}=1;rw_{i}=rt_{i}%32;ri_{i}=(rt_{i}*23+{i}+1)&4095;end',
      f's_ctrl_{i}_ar_valid=!reset&&ractive_{i}&&!rpending_{i}&&rnd()%4!=0;s_ctrl_{i}_ar_bits_addr=(32\'h3b187100|((rw_{i}&31)<<2));s_ctrl_{i}_ar_bits_id=ri_{i};s_ctrl_{i}_ar_bits_len=0;s_ctrl_{i}_ar_bits_burst=1;s_ctrl_{i}_ar_bits_size=2;s_ctrl_{i}_r_ready=!reset&&rnd()%5!=0;',
      f's_hostRValid_{i}=rnd()%3==0;s_hostRReady_{i}=rnd()%4!=0;s_hostBValid_{i}=rnd()%3==0;s_hostBReady_{i}=rnd()%4!=0;s_hostRResp_{i}=rnd()%4;s_hostBResp_{i}=rnd()%4;']

def mmio_model_sample(i):
    # These are exactly the original histogram ranges and pre-edge outstanding
    # transactions. The fifth allocated bin remains untouched by Scala's zip.
    return [f'begin int count,bin;count=na_{i}-retw_{i};bin=count==0?0:count<=2?1:count<=4?2:count<=8?3:4;if(bin<4)expected_{i}[4+bin]++;count=nr_{i}-rr_{i};bin=count==0?0:count<=2?1:count<=4?2:count<=8?3:4;if(bin<4)expected_{i}[9+bin]++;end',
      f'if(s_requests_{i}_w_valid&&s_requests_{i}_w_ready)expected_{i}[14]++;if(s_targetRead_{i}_valid&&s_targetRead_{i}_ready)expected_{i}[15]++;if(s_requests_{i}_aw_valid&&s_requests_{i}_aw_ready)expected_{i}[16]++;if(s_requests_{i}_ar_valid&&s_requests_{i}_ar_ready)expected_{i}[17]++;']

def mmio_host_sample(i,cap):
    # Timing-state shadow was advanced above; compare old readback using the
    # snapshot taken before those updates, then apply host writes/errors/reset.
    return [f'if(!reset)begin',
      f'if(s_ctrl_{i}_r_valid)begin int word;word=rw_{i}<21?rw_{i}:0;if(!rpending_{i}||s_ctrl_{i}_r_bits_id!=ri_{i}||s_ctrl_{i}_r_bits_data!==before_{i}[word])$fatal(1,"model {i} independent MMIO readback mismatch word=%0d got=%h expected=%h",word,s_ctrl_{i}_r_bits_data,before_{i}[word]);end',
      f'if(s_ctrl_{i}_b_valid&&(!wc_{i}||s_ctrl_{i}_b_bits_id!=wi_{i}))$fatal(1,"model {i} independent write response mismatch");',
      f'if(wa_{i}&&wd_{i}&&!wc_{i})begin int word;word=ww_{i}&31;if(word<21)begin if(word<4||word==18)expected_{i}[word]=wv_{i};else $fatal(1,"test issued read-only write");wc_{i}=1;mmio_writes++;if(!s_fire_{i})paused_writes++;if(s_ctrl_{i}_w_bits_strb==0)zero_strobe_writes++;if(wv_{i}>255)wide_program_words++;end else invalid_write_waits++;end',
      f'if(s_ctrl_{i}_aw_valid&&s_ctrl_{i}_aw_ready)wa_{i}=1;if(s_ctrl_{i}_w_valid&&s_ctrl_{i}_w_ready)wd_{i}=1;',
      f'if(s_ctrl_{i}_b_valid&&s_ctrl_{i}_b_ready)begin wa_{i}=0;wd_{i}=0;wc_{i}=0;wactive_{i}=0;wt_{i}++;end',
      f'if(s_ctrl_{i}_ar_valid&&s_ctrl_{i}_ar_ready)rpending_{i}=1;if(s_ctrl_{i}_r_valid&&s_ctrl_{i}_r_ready)begin mmio_reads++;if(rw_{i}>=21)invalid_reads++;rpending_{i}=0;ractive_{i}=0;rt_{i}++;end',
      f'if(s_hostRValid_{i}&&s_hostRReady_{i}&&s_hostRResp_{i}!=0)begin expected_{i}[19]=s_hostRResp_{i};host_error_captures++;end;if(s_hostBValid_{i}&&s_hostBReady_{i}&&s_hostBResp_{i}!=0)begin expected_{i}[20]=s_hostRResp_{i};host_error_captures++;end;',
      'end',
      f'if(s_fire_{i}&&s_modelReset_{i})begin for(int word=4;word<18;word++)expected_{i}[word]=0;end',
      f'if(reset)begin for(int word=0;word<21;word++)expected_{i}[word]=0;expected_{i}[0]=30;expected_{i}[1]=30;expected_{i}[2]={cap};expected_{i}[3]={cap};end']
'''
# Snapshot old readback before any edge-based independent model updates.
s=s.replace("f'logic [31:0] expected_{i}[21];", "f'logic [31:0] before_{i}[21];logic [31:0] expected_{i}[21];")
s=s.replace("f'if(s_cycle_{i}!==tc_{i})", "f'for(int word=0;word<21;word++)before_{i}[word]=expected_{i}[word];',f'if(s_cycle_{i}!==tc_{i})")
s=s.replace('def main():',helpers+'\ndef main():')
Path('sims/firesim/sim/goldengate-circt/test/Transforms/MultiFASEDMMIORTLTest.py').write_text(s)
