module Leaf(input a, output y);assign y=a;endmodule
module Top(input a,output y);generate if(0) begin OtherLeaf f(.bad(a),.y(y));end else begin Leaf f(.a(a),.y(y));end endgenerate endmodule
