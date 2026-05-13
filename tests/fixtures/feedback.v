module top(input a, output y);
  wire n1, n2;
  AND2X1 u1 (.A(a), .B(n2), .Y(n1));
  INVX1 u2 (.A(n1), .Y(n2));
  assign y = n1;
endmodule
