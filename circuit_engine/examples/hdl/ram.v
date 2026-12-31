// Kubara HDL example: 16x8 memory with self-checking readback.
// Hand calculation:
//   Write pattern mem[i] = (i*A5 + 3D) mod 100h for i=0..15, read back after each
//   write; then bulk-verify; an unwritten bank (mem[9:0] never touched here before t=1)
//   must read x (four-state honesty, not a fabricated zero).
//   Pattern table (i*0xA5+0x3D mod 256, hand-checked):
//     0:3D 1:E2 2:87 3:2C 4:D1 5:76 6:1B 7:C0   (8:65 9:0A 10:AF 11:54 12:F9 13:9E 14:43 15:E8)
//   Only addresses 0..7 are written, so bank C must still read all-x at the end.
`timescale 1ns/1ns

module ram16x8(input clk, wen, input [3:0] addr, input [7:0] din, output [7:0] dout);
  reg [7:0] mem [0:15];
  always @(posedge clk)
    if (wen) mem[addr] <= din;
  assign dout = mem[addr];          // combinational read path
endmodule

module tb;
  reg clk, wen;
  reg [3:0] addr;
  reg [7:0] din;
  wire [7:0] dout;
  integer i, errors;
  reg [7:0] expectv;

  ram16x8 dut(.clk(clk), .wen(wen), .addr(addr), .din(din), .dout(dout));
  always #5 clk = ~clk;

  function [7:0] pattern; input [3:0] k;
    pattern = (k * 8'hA5 + 8'h3D);          // affine map mod 256, table above
  endfunction

  initial begin
    clk = 0; wen = 0; addr = 0; din = 0; errors = 0;
    // (1) unwritten read-back is x, NOT 0 (device starts fully unknown)
    #1;
    if (dout[0] === 1'bx) $display("unwritten word reads x: ok (%b)", dout);
    else begin $display("FAIL: unwritten word should be x, got %b", dout); errors = errors + 1; end
    // (2) write 8 words, check each read port after its write edge
    for (i = 0; i < 8; i = i + 1) begin
      @(negedge clk);
      addr = i[3:0]; din = pattern(i[3:0]); wen = 1;
      @(posedge clk); #1; wen = 0;
      if (dout !== pattern(i[3:0])) begin
        $display("FAIL write@%0d: got %h want %h", i, dout, pattern(i[3:0]));
        errors = errors + 1;
      end
    end
    // (3) bulk re-read in a different order (random-ish walk), values must persist
    for (i = 7; i >= 0; i = i - 1) begin
      @(negedge clk); addr = i[3:0];
      @(posedge clk); #1;
      expectv = pattern(i[3:0]);
      if (dout !== expectv) begin
        $display("FAIL reread@%0d: got %h want %h", i, dout, expectv);
        errors = errors + 1;
      end
    end
    // (4) the upper bank was never written -> still fully x
    @(negedge clk); addr = 4'hC;
    @(posedge clk); #1;
    if (dout !== 8'hxx) begin
      $display("FAIL untouched bank reads %h; expected x", dout); errors = errors + 1;
    end
    if (errors == 0) $display("ALL RAM CHECKS PASSED at t=%0t", $time);
    assert (errors == 0) else $error("ram example errors=%0d", errors);
    $finish;
  end
endmodule
