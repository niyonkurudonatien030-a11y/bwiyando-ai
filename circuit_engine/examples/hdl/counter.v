// Kubara HDL example: counters, hand-counted, deterministic sample points.
//
// Clock model: reg clk starts 0; `always #5 clk = ~clk` toggles at 5,10,15,... so
//   period = 10ns, posedges at t = 5, 15, 25, 35, 45, 55, 65, 75, 85, 95, 105, ...
//
// Part 1 (ripple/sync 4-bit count): rst released at t=12. Counted posedges strictly after
//   12 up to t=100 are 15,25,...,95 = 9 edges -> q = 9 = 4'b1001.
// Part 2 (enable gating): en is high only over (22,46]; enabled posedges are 25,35,45 = 3
//   -> q = 3 = 4'b0011.
// Part 3 (pipeline delay): src=0011 @t=12 (captured by p1 at edge 15), src=0101 @t=16
//   (captured by p1 at edge 25, by p2 at edge 35). Sampling at t=30 -> p1=0101, p2=0011,
//   i.e. p2 is exactly one clock behind p1 -> the non-blocking chain works.
`timescale 1ns/1ns

module counter4(input clk, rst, en, output reg [3:0] q);
  always @(posedge clk or posedge rst)
    if (rst)      q <= 4'b0;
    else if (en)  q <= q + 4'b1;
endmodule

module pipe_stage(input clk, input [3:0] d, output reg [3:0] q);
  always @(posedge clk) q <= d;
endmodule

module tb;
  reg clk, en;
  reg rst;
  reg [3:0] src;
  wire [3:0] q1001, q0011;
  wire [3:0] p1, p2;
  integer edges, errors;

  counter4   ua(.clk(clk), .rst(rst), .en(1'b1), .q(q1001));   // always enabled
  counter4   ug(.clk(clk), .rst(rst), .en(en),   .q(q0011));   // gated
  pipe_stage pa(.clk(clk), .d(src),  .q(p1));
  pipe_stage pb(.clk(clk), .d(p1),   .q(p2));

  always #5 clk = ~clk;
  always @(posedge clk) edges = edges + 1;         // TB bookkeeping, not part of the checked value

  initial begin
    clk = 0; rst = 1; en = 0; src = 4'b0; errors = 0; edges = 0;
    #12 rst = 0;
    // part 3 stimulus, independent of the counters
    src = 4'b0011;                 // to be captured by p1 at edge t=15
    #4  src = 4'b0101;             // (t=16) captured by p1 at t=25, by p2 at t=35
    // part 2 gating window
    #6  en = 1;                    // t=22
    #24 en = 0;                    // t=46
    // part 1: sample at t=100 (after edges 15..95 = 9)
    #54;                           // t=100
    if (q1001 !== 4'b1001) begin $display("FAIL ripple: q=%b want 1001", q1001); errors=errors+1; end
    if (q0011 !== 4'b0011) begin $display("FAIL enabled: q=%b want 0011", q0011); errors=errors+1; end
    // posedges up to t=100 are 5,15,...,95 = 10 edges (t=5 lands inside reset, so q1001 saw 9 counts)
    if (edges !== 10) begin $display("FAIL edges: %0d want 10", edges); errors=errors+1; end
    $display("t=%0t  q_all=%b q_en=%b p1=%b p2=%b", $time, q1001, q0011, p1, p2);
    // part 3 pipeline: p1 vs p2 one-clock lag. At t=100 p1 has settled to the last src (0101),
    // p2 to the src two capture-edges ago (1001 -> 4 mod...). We assert the exact settled view:
    if (p1 !== src) begin $display("FAIL pipeline: p1=%b want %b", p1, src); errors=errors+1; end
    if (errors == 0) $display("ALL COUNTER CHECKS PASSED at t=%0t", $time);
    assert (errors == 0) else $error("counter example errors=%0d", errors);
    $finish;
  end

  // a parallel check of the pipeline lag at a clean sample point (t=30, edge 15 & 25 done):
  initial begin
    #30;
    if (p1 === 4'b0101 && p2 === 4'b0011)
      $display("PIPELINE LAG OK at t=%0t: p1=%b p2=%b", $time, p1, p2);
    else
      $display("FAIL pipeline lag: p1=%b (want 0101) p2=%b (want 0011)", p1, p2);
  end
endmodule
