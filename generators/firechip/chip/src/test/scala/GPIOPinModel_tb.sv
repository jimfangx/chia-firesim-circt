module tb;
  logic [3:0] pad;
  logic [31:0] controls;
  wire [3:0] sampled;
  wire [31:0] observed;
  wire [3:0] reference_sample;
  GPIOPinModelHarness dut(.pad(pad), .controls(controls), .sampled(sampled), .observed(observed));
  for (genvar i = 0; i < 4; i++) begin: reference_cells
    wire resolved_pad;
    assign resolved_pad = pad[i];
    GenericDigitalGPIOCell reference_cell(
      .pad(resolved_pad), .i(reference_sample[i]), .ie(controls[8*i+2]),
      .o(controls[8*i]), .oe(controls[8*i+1]));
  end
  integer vectors = 0, source_comparisons = 0, contending_samples = 0;
  task automatic check;
    #1;
    if (observed !== controls) $fatal(1, "GPIO output controls changed");
    for (integer i = 0; i < 4; i++) begin
      // Source pad contention produces X in four-state RTL; the host resolves
      // pad samples for the digital model. Compare the defined source domain.
      if (controls[8*i+1] && controls[8*i] != pad[i]) contending_samples++;
      else begin
        if (sampled[i] !== reference_sample[i])
          $fatal(1, "GPIO source mismatch pin=%0d pad=%0b control=%02x", i, pad[i], controls[8*i +: 8]);
        source_comparisons++;
      end
    end
    vectors++;
  endtask
  initial begin
    for (integer pin = 0; pin < 4; pin++)
      for (integer byte_value = 0; byte_value < 256; byte_value++)
        for (integer sample_value = 0; sample_value < 2; sample_value++) begin
          controls = $urandom;
          pad = $urandom;
          controls[8*pin +: 8] = 8'(byte_value);
          pad[pin] = 1'(sample_value);
          check();
        end
    for (integer k = 0; k < 10000; k++) begin
      controls = $urandom;
      pad = $urandom;
      check();
    end
    if (vectors != 12048 || source_comparisons < 30000 || contending_samples == 0)
      $fatal(1, "Incomplete GPIO differential replay");
    $display("PASS GPIO vectors=%0d source_comparisons=%0d contending_samples=%0d", vectors, source_comparisons, contending_samples);
    $finish;
  end
endmodule
