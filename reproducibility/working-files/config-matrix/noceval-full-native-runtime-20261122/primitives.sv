module BUFGCE #(parameter CE_TYPE="SYNC",parameter IS_CE_INVERTED=1'b0,parameter IS_I_INVERTED=1'b0)(input I,CE,output O);reg enabled;wire clk=I^IS_I_INVERTED;always_latch if(!clk)enabled=CE^IS_CE_INVERTED;assign O=clk&enabled;endmodule
module AbstractClockGate(input I,CE,output O);reg enabled;always_latch if(!I)enabled=CE;assign O=I&enabled;endmodule
