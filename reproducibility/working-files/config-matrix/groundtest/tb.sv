module tb;
  bit clock=0,reset=0,valid=0,payload=0,write_valid=0,read_ready=0;
  bit [31:0] write_bits=0;
  bit [3:0] wstrb=0;
  wire ready,read_valid,write_ready;
  wire [31:0] read_bits;
  GGGroundTestBridge dut(.clock(clock),.reset(reset),.hPort_success_ready(ready),
    .hPort_success_valid(valid),.hPort_success_bits(payload),.mcr_read_0_ready(read_ready),
    .mcr_read_0_valid(read_valid),.mcr_read_0_bits(read_bits),.mcr_write_0_ready(write_ready),
    .mcr_write_0_valid(write_valid),.mcr_write_0_bits(write_bits),.mcr_wstrb(wstrb));
  bit sticky,shadow;
  integer cycles=0,invalid_samples=0,writes=0,resets=0;
  task step;
    bit next_sticky,next_shadow;
    begin
      #2;
      if(ready!==1 || read_valid!==1 || write_ready!==1 || read_bits!=={31'b0,shadow})
        $fatal(1,"pre-edge mismatch cycle=%0d data=%0h expected=%0h",cycles,read_bits,shadow);
      next_sticky=reset?0:(sticky|payload);
      next_shadow=write_valid?write_bits[0]:sticky;
      invalid_samples+=!valid&&payload;
      writes+=write_valid;resets+=reset;
      clock=1;#2;sticky=next_sticky;shadow=next_shadow;
      if(read_bits!=={31'b0,shadow})$fatal(1,"post-edge mismatch cycle=%0d",cycles);
      clock=0;#2;cycles++;
    end
  endtask
  initial begin
    // Seed both arbitrary state bits independently; no reset assumption for
    // the shadow. The test then checks actual emitted RTL across host cycles.
    for(integer state_bits=0;state_bits<4;state_bits++)begin
      dut.successSticky=1'(state_bits);dut.success=1'(state_bits>>1);
      sticky=1'(state_bits);shadow=1'(state_bits>>1);
      for(integer i=0;i<2000;i++)begin
        reset=($urandom_range(0,13)==0);valid=1'($urandom);payload=1'($urandom);
        write_valid=1'($urandom);write_bits=$urandom;read_ready=1'($urandom);wstrb=4'($urandom);
        step();
      end
    end
    if(invalid_samples==0||writes==0||resets==0)$fatal(1,"missing coverage");
    $display("PASS GroundTest RTL replay cycles=%0d invalid_payload_samples=%0d writes=%0d resets=%0d",cycles,invalid_samples,writes,resets);
    $finish;
  end
endmodule
