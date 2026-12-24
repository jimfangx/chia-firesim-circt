module tb;
  logic clock=0,reset=0;
  logic w_write_ready=0;
  logic w_write_valid;
  logic [31:0] w_write_bits_addr;
  logic [31:0] w_write_bits_len;
  logic w_zero_ready=0;
  logic w_zero_valid;
  logic w_zero_finished=0;
  logic w_mcr_read_0_ready=0;
  logic w_mcr_read_0_valid;
  logic [31:0] w_mcr_read_0_bits;
  logic w_mcr_write_0_ready;
  logic w_mcr_write_0_valid=0;
  logic [31:0] w_mcr_write_0_bits=0;
  logic w_mcr_read_1_ready=0;
  logic w_mcr_read_1_valid;
  logic [31:0] w_mcr_read_1_bits;
  logic w_mcr_write_1_ready;
  logic w_mcr_write_1_valid=0;
  logic [31:0] w_mcr_write_1_bits=0;
  logic w_mcr_read_2_ready=0;
  logic w_mcr_read_2_valid;
  logic [31:0] w_mcr_read_2_bits;
  logic w_mcr_write_2_ready;
  logic w_mcr_write_2_valid=0;
  logic [31:0] w_mcr_write_2_bits=0;
  logic w_mcr_read_3_ready=0;
  logic w_mcr_read_3_valid;
  logic [31:0] w_mcr_read_3_bits;
  logic w_mcr_write_3_ready;
  logic w_mcr_write_3_valid=0;
  logic [31:0] w_mcr_write_3_bits=0;
  logic w_mcr_read_5_ready=0;
  logic w_mcr_read_5_valid;
  logic [31:0] w_mcr_read_5_bits;
  logic w_mcr_write_5_ready;
  logic w_mcr_write_5_valid=0;
  logic [31:0] w_mcr_write_5_bits=0;
  logic [3:0] w_mcr_wstrb=0;
  logic r_write_6_ready;
  logic r_write_6_valid=0;
  logic [31:0] r_write_6_bits=0;
  logic r_read_6_valid;
  logic [31:0] r_read_6_bits;
  logic r_write_7_ready;
  logic r_write_7_valid=0;
  logic [31:0] r_write_7_bits=0;
  logic r_read_7_valid;
  logic [31:0] r_read_7_bits;
  logic r_read_7_ready=0;
  logic r_mem_ar_ready=0;
  logic r_mem_ar_valid;
  logic [31:0] r_mem_ar_bits_addr;
  GGLoadMemWriteMMIOBank writeDUT(.clock(clock),.reset(reset),.write_ready(w_write_ready),.write_valid(w_write_valid),.write_bits_addr(w_write_bits_addr),.write_bits_len(w_write_bits_len),.zero_ready(w_zero_ready),.zero_valid(w_zero_valid),.zero_finished(w_zero_finished),.mcr_read_0_ready(w_mcr_read_0_ready),.mcr_read_0_valid(w_mcr_read_0_valid),.mcr_read_0_bits(w_mcr_read_0_bits),.mcr_write_0_ready(w_mcr_write_0_ready),.mcr_write_0_valid(w_mcr_write_0_valid),.mcr_write_0_bits(w_mcr_write_0_bits),.mcr_read_1_ready(w_mcr_read_1_ready),.mcr_read_1_valid(w_mcr_read_1_valid),.mcr_read_1_bits(w_mcr_read_1_bits),.mcr_write_1_ready(w_mcr_write_1_ready),.mcr_write_1_valid(w_mcr_write_1_valid),.mcr_write_1_bits(w_mcr_write_1_bits),.mcr_read_2_ready(w_mcr_read_2_ready),.mcr_read_2_valid(w_mcr_read_2_valid),.mcr_read_2_bits(w_mcr_read_2_bits),.mcr_write_2_ready(w_mcr_write_2_ready),.mcr_write_2_valid(w_mcr_write_2_valid),.mcr_write_2_bits(w_mcr_write_2_bits),.mcr_read_3_ready(w_mcr_read_3_ready),.mcr_read_3_valid(w_mcr_read_3_valid),.mcr_read_3_bits(w_mcr_read_3_bits),.mcr_write_3_ready(w_mcr_write_3_ready),.mcr_write_3_valid(w_mcr_write_3_valid),.mcr_write_3_bits(w_mcr_write_3_bits),.mcr_read_5_ready(w_mcr_read_5_ready),.mcr_read_5_valid(w_mcr_read_5_valid),.mcr_read_5_bits(w_mcr_read_5_bits),.mcr_write_5_ready(w_mcr_write_5_ready),.mcr_write_5_valid(w_mcr_write_5_valid),.mcr_write_5_bits(w_mcr_write_5_bits),.mcr_wstrb(w_mcr_wstrb));
  GGLoadMemReadRequests readDUT(.clock(clock),.reset(reset),.write_6_ready(r_write_6_ready),.write_6_valid(r_write_6_valid),.write_6_bits(r_write_6_bits),.read_6_valid(r_read_6_valid),.read_6_bits(r_read_6_bits),.write_7_ready(r_write_7_ready),.write_7_valid(r_write_7_valid),.write_7_bits(r_write_7_bits),.read_7_valid(r_read_7_valid),.read_7_bits(r_read_7_bits),.read_7_ready(r_read_7_ready),.mem_ar_ready(r_mem_ar_ready),.mem_ar_valid(r_mem_ar_valid),.mem_ar_bits_addr(r_mem_ar_bits_addr));
  localparam BITS=32;

  localparam logic [63:0] MASK=(64'h1<<BITS)-1;
  int unsigned seed=32'h597461ab;
  function automatic int unsigned random32();
    seed^=seed<<13;seed^=seed>>17;seed^=seed<<5;return seed;
  endfunction
  logic [31:0] low=0,queue[2];
  int count=0,head=0,tail=0,pushes=0,pops=0,reset_writes=0,unstroked=0;
  bit push,pop;
  initial begin
    reset=1;
    w_mcr_write_1_valid=1;w_mcr_write_1_bits=0;
    #1;clock=1;#1;clock=0;#1;
    for(int cycle=0;cycle<6000;cycle++)begin
      reset=(cycle%19)==0;
      w_write_ready=random32()&1;w_zero_ready=random32()&1;w_zero_finished=random32()&1;
      w_mcr_write_0_valid=random32()&1;w_mcr_write_0_bits=random32();
      w_mcr_write_1_valid=random32()&1;w_mcr_write_1_bits=random32();
      w_mcr_write_2_valid=random32()&1;w_mcr_write_2_bits=random32();
      w_mcr_write_3_valid=random32()&1;w_mcr_write_3_bits=random32();
      w_mcr_wstrb=random32()&15;
      r_write_6_valid=random32()&1;r_write_6_bits=random32();
      r_write_7_valid=random32()&1;r_write_7_bits=random32();r_mem_ar_ready=random32()&1;
      #1;
      if(w_mcr_read_0_bits!==0 || r_read_6_bits!==0)$fatal(1,"zero-width high MMIO readback");
      if(w_mcr_read_1_bits!==low || w_write_bits_addr!==(64'(low)&MASK))$fatal(1,"low address/readback truncation");
      if(w_write_bits_len!==(64'(w_mcr_write_2_bits)&MASK))$fatal(1,"length truncation");
      if(w_write_valid!==w_mcr_write_2_valid || w_zero_valid!==w_mcr_write_3_valid)$fatal(1,"request valid");
      if(w_mcr_write_2_ready!==w_write_ready || w_mcr_write_3_ready!==w_zero_ready)$fatal(1,"request ready");
      if(w_mcr_read_5_bits!=={31'b0,w_zero_finished})$fatal(1,"zero completion readback");
      if(r_write_7_ready!==(count<2) || r_mem_ar_valid!==(count>0))$fatal(1,"queue backpressure/flow");
      if(count>0 && r_mem_ar_bits_addr!==queue[head])$fatal(1,"read address ordering/truncation");
      if(r_write_6_ready!==1 || r_read_6_valid!==1 || r_read_7_valid!==0 || r_read_7_bits!==0)$fatal(1,"read permissions");
      push=(count<2)&&r_write_7_valid;pop=(count>0)&&r_mem_ar_ready;
      #1;clock=1;#1;
      if(w_mcr_write_1_valid)begin
        low=w_mcr_write_1_bits&MASK;
        reset_writes+=reset;unstroked+=(w_mcr_wstrb==0);
      end
      if(push)begin queue[tail]=r_write_7_bits&MASK;tail^=1;pushes++;end
      if(pop)begin head^=1;pops++;end
      count=count+int'(push)-int'(pop);
      if(reset)begin count=0;head=0;tail=0;end
      if(w_mcr_read_0_bits!==0 || r_read_6_bits!==0 || w_mcr_read_1_bits!==low)$fatal(1,"post-edge MMIO update");
      clock=0;#1;
    end
    if(pushes<1000 || pops<1000 || reset_writes<100 || unstroked<100)$fatal(1,"missing coverage");
    $display("PASS bits=%0d cycles=6000 pushes=%0d pops=%0d reset_writes=%0d zero_strobe_writes=%0d",BITS,pushes,pops,reset_writes,unstroked);
    $finish;
  end
endmodule
