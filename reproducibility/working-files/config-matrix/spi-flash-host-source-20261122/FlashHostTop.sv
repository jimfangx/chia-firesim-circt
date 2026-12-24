// Test/host wrapper only. The flash, protocol controller and DPI memory are
// instantiated from the unchanged original TestChipIP source files.
module FlashHostTop #(
  parameter bit READONLY = 1,
  parameter longint CAPACITY_BYTES = 268435456
)(
  input sck, cs, reset,
  input [3:0] mcu_out, mcu_drive,
  output [3:0] resolved, flash_out, flash_drive
);
  wire [3:0] dq;
  for (genvar i=0; i<4; i=i+1) begin
    assign dq[i] = mcu_drive[i] ? mcu_out[i] : 1'bz;
  end
  SimSPIFlashModel #(.PLUSARG("spiflash0"),.READONLY(READONLY),
    .CAPACITY_BYTES(CAPACITY_BYTES)) flash(
    .sck(sck),.cs_0(cs),.reset(reset),
    .dq_0(dq[0]),.dq_1(dq[1]),.dq_2(dq[2]),.dq_3(dq[3])
  );
  assign resolved = dq;
  assign flash_out = flash.dq_out;
  assign flash_drive = flash.dq_drive;
endmodule
