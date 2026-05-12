module child(input i, output o);
  INVX1 uinv (.A(i), .Y(o));
endmodule

module top(input clk, input a, input b, output y);
  wire n1;
  wire q;
  wire tied;

  NAND2X1 u1 (.A(a), .B(b), .Y(n1));
  DFFPOSX1 u2 (.D(n1), .CLK(clk), .Q(q));
  INVX1 u3 (.A(1'b1), .Y(tied));
  child u4 (.i(q), .o(y));
  UNKX1 u5 (.A(a), .Y(n1));
  assign y = q;
endmodule
