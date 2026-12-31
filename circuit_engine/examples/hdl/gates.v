// Kubara HDL example: gates -- combinational basics and 4-state behaviour.
// Self-checking: every expected value below is a hand-written truth-table entry.
// Bit-true hand calcs:
//   half-adder  s=a^b, c=a&b  ->  (0,0)=00 (0,1)=01 (1,0)=01 (1,1)=10
//   full-adder of (1,1,1)     ->  sum=1 carry=1 (1+1+1 = 3 = 2'b11)
//   undriven net is z; a reg is x until assigned; two drivers conflict -> x
`timescale 1ns/1ns

module half_adder(input a, b, output s, c);
  xor xs(s, a, b);
  and xc(c, a, b);
endmodule

module full_adder(input a, b, cin, output sum, cout);
  wire w1, w2, w3;
  xor  x1(w1, a, b);
  xor  x2(sum, w1, cin);
  and  a1(w2, a, b);
  and  a2(w3, w1, cin);
  or   o1(cout, w2, w3);
endmodule

module tb;
  reg a, b, cin;
  wire s, c, sum, cout;
  wire pulled, orphan;
  integer err;
  half_adder  ha(.a(a), .b(b), .s(s), .c(c));
  full_adder  fa(.a(a), .b(b), .cin(cin), .sum(sum), .cout(cout));
  pullup pu(pulled);                 // a resistor-pulled net resolves to 1, not x

  task expect2(input [1:0] got, input [1:0] want, input [31:0] tag);
    if (got !== want) begin
      $display("FAIL %0d: got %b want %b", tag, got, want);
      err = err + 1;
    end
  endtask

  initial begin
    err = 0;
    a=0; b=0; #1; expect2({c,s}, 2'b00, 0);
    a=0; b=1; #1; expect2({c,s}, 2'b01, 1);
    a=1; b=0; #1; expect2({c,s}, 2'b01, 2);
    a=1; b=1; #1; expect2({c,s}, 2'b10, 3);   // 1+1 = 10b
    cin=1;        #1; expect2({cout,sum}, 2'b11, 4); // 1+1+1 = 11b
    a=0; b=0; cin=0; #1; expect2({cout,sum}, 2'b00, 5);
    a=1; b=1; cin=0; #1; expect2({cout,sum}, 2'b10, 6); // 1+1+0 = 10b
    $display("half+full adder hand truth-table: %0d errors", err);
    $display("undriven net      = %b (expect z), pulled-up = %b (expect 1)", orphan, pulled);
    assert (orphan === 1'bz) else $error("undriven net should be z");
    assert (pulled === 1'b1) else $error("pullup net should read 1");
    if (err == 0) $display("ALL GATE CHECKS PASSED at t=%0t", $time);
    $finish;
  end
endmodule
