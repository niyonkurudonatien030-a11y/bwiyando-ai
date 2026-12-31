// Kubara HDL example: parameterised PWM -- duty measured by the TB, hand-verified.
//
// Hand calculation (MOD=8 counter, out = cnt<d, sampled one step after each posedge):
//   reset released t=7; posedges 15,25,...; after the edge at 15+10k the counter holds
//   cnt = (k+1) mod 8, so the 8-sample window shows cnt = 1,2,3,4,5,6,7,0
//     d=3 -> cnt<3 for {1,2,0}          = 3 highs of 8   -> 3/8
//     d=5 -> cnt<5 for {1,2,3,4,0}      = 5 highs of 8   -> 5/8
//   The TB *counts* highs and asserts exactly these numbers; a regression prints FAIL.
`timescale 1ns/1ns

module pwm(input clk, rst, input [2:0] d, output wire out);
  reg [2:0] cnt;
  always @(posedge clk or posedge rst)
    if (rst) cnt <= 3'd0;
    else     cnt <= cnt + 3'd1;
  assign out = (cnt < d);
endmodule

module tb;
  reg clk, rst;
  reg [2:0] d;
  wire out;
  integer k, high, errors;

  pwm dut(.clk(clk), .rst(rst), .d(d), .out(out));
  always #5 clk = ~clk;

  task window(input [31:0] expect_high, input [63:0] tag);
    begin
      high = 0;
      for (k = 0; k < 8; k = k + 1) begin
        @(posedge clk);
        #1;                                  // sample the settled value after the edge
        if (out === 1'b1) high = high + 1;
      end
      if (high !== expect_high[3:0]) begin
        $display("FAIL %0d-window: high count %0d want %0d", tag, high, expect_high);
        errors = errors + 1;
      end
    end
  endtask

  initial begin
    clk = 0; rst = 1; d = 3'd3; errors = 0;
    #7 rst = 0;
    window(4'd3, 0);                          // d=3: exactly 3 of 8 clocks high
    d = 3'd5;
    window(4'd5, 0);                          // d=5: exactly 5 of 8 clocks high
    if (errors == 0) $display("ALL PWM WINDOW CHECKS PASSED at t=%0t (3/8 then 5/8)", $time);
    assert (errors == 0) else $error("pwm example errors=%0d", errors);
    $finish;
  end
endmodule
