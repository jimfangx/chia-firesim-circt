module Leaf(input a, output y);assign y=a;endmodule
module Top(input a,output y);Leaf f(.bad(a),.y(y));endmodule
