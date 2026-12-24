module RamProbe(input clk, input read, input write, input [3:0] wren, input [5:0] waddr, input [5:0] raddr, input [31:0] wdata, output [255:0] sync_data, output [255:0] async_data);
for(genvar i=0;i<8;i++) begin
  VX_dp_ram #(.DATAW(32),.SIZE(64),.WRENW((i&4)?4:1),.LUTRAM(i&1),.NO_RWCHECK((i>>1)&1),.OUT_REG(1)) s (.clk(clk),.read(read),.write(write),.wren((i&4)?wren:wren[0]),.waddr(waddr),.raddr(raddr),.wdata(wdata),.rdata(sync_data[32*i+:32]));
  VX_dp_ram #(.DATAW(32),.SIZE(64),.WRENW((i&4)?4:1),.LUTRAM(i&1),.NO_RWCHECK((i>>1)&1),.OUT_REG(0)) a (.clk(clk),.read(read),.write(write),.wren((i&4)?wren:wren[0]),.waddr(waddr),.raddr(raddr),.wdata(wdata),.rdata(async_data[32*i+:32]));
end
endmodule
