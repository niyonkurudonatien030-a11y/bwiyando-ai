// Kubara HDL example: an 8-bit stored-program CPU running a hand-traceable countdown loop.
//
// ISA: 16-bit instruction word = {opcode[3:0], operand[11:0]}. One instruction per clock.
//   LDI v  (0): A  = v            STA a (1): M[a] = A      LDA a (2): A = M[a]
//   ADD a  (3): A += M[a]         DEC a (4): M[a] -= 1     JNZ t (5): if M[0]!=0 goto t
//   HLT    (6): halt
// Program (assembled in this file's data below), computing 4+3+2+1 = 10:
//   0: LDI 4     A=4
//   1: STA 0     M[0]=4          (loop counter)
//   2: LDI 0     A=0             (running sum)
//   3: ADD 0     A += M[0]       <- loop head
//   4: DEC 0     M[0] -= 1
//   5: JNZ 3     M[0]!=0 -> pc=3
//   6: STA 1     M[1]=A          (store the sum)
//   7: HLT
//
// Hand trace of A / M[0] before each jump: A=4,M0=3 | A=7,M0=2 | A=9,M0=1 | A=10,M0=0 (exit).
// The TB asserts the final architectural state exactly:  A=10, M[1]=10, M[0]=0, halted=1, pc=8.
`timescale 1ns/1ns

module cpu8(input clk, input run, output reg [3:0] pc, output reg [15:0] a, output reg halted);
  reg [15:0] prog [0:15];
  reg [15:0] mem  [0:15];
  reg [3:0]  opcode;
  reg [11:0] operand;
  reg [15:0] ir;

  initial begin
    pc = 4'd0; a = 16'd0; halted = 1'b0; ir = 16'd0;      // reset / power-on state
  end

  always @(posedge clk) begin
    if (run && !halted) begin
      ir      = prog[pc];
      opcode  = ir[15:12];
      operand = ir[11:0];
      case (opcode)
        4'd0: a = {4'd0, operand};             // LDI (12-bit imm zero-extended)
        4'd1: mem[operand[3:0]] = a;           // STA
        4'd2: a = mem[operand[3:0]];           // LDA
        4'd3: a = a + mem[operand[3:0]];        // ADD
        4'd4: mem[operand[3:0]] = mem[operand[3:0]] - 16'd1;         // DEC
        4'd5: if (mem[4'd0] !== 16'd0) pc = operand[3:0];            // JNZ
        4'd6: begin halted = 1'b1; pc = pc + 4'd1; end               // HLT
        default: a = a;
      endcase
      if (opcode !== 4'd5 && opcode !== 4'd6) pc = pc + 4'd1;        // sequential (except taken jump/halt)
      if (opcode === 4'd5 && mem[4'd0] === 16'd0) pc = pc + 4'd1;    // JNZ not taken -> advance
    end
  end
endmodule

module tb;
  reg clk, run;
  wire [3:0] pc;
  wire [15:0] a;
  wire halted;
  integer errors;

  cpu8 dut(.clk(clk), .run(run), .pc(pc), .a(a), .halted(halted));
  always #5 clk = ~clk;

  localparam LDI=4'd0, STA=4'd1, LDA=4'd2, ADD=4'd3, DEC=4'd4, JNZ=4'd5, HLT=4'd6;

  // assemble the program into the CPU's ROM through hierarchical writes
  task assemble;
    begin
      dut.prog[0]  = {LDI, 12'd4};
      dut.prog[1]  = {STA, 12'd0};
      dut.prog[2]  = {LDI, 12'd0};
      dut.prog[3]  = {ADD, 12'd0};
      dut.prog[4]  = {DEC, 12'd0};
      dut.prog[5]  = {JNZ, 12'd3};
      dut.prog[6]  = {STA, 12'd1};
      dut.prog[7]  = {HLT, 12'd0};
      dut.prog[8]  = 16'h0000;
      dut.mem[0]   = 16'h0;
      dut.mem[1]   = 16'h0;
    end
  endtask

  initial begin
    clk = 0; run = 0; errors = 0;
    assemble();
    @(negedge clk) run = 1;
    // the program needs 8 fetches: 2 init + (4 loop iterations) + store + halt -> watch halt
    wait (halted === 1'b1);
    @(negedge clk);
    run = 0;
    $display("CPU result: A=%0d (want 10) M0=%0d (want 0) M1=%0d (want 10) pc=%0d (want 8) halt=%b",
             a, dut.mem[0], dut.mem[1], pc, halted);
    if (a !== 16'd10)       begin $display("FAIL A=%0d want 10", a); errors=errors+1; end
    if (dut.mem[0] !== 0)   begin $display("FAIL M0=%0d want 0", dut.mem[0]); errors=errors+1; end
    if (dut.mem[1] !== 16'd10) begin $display("FAIL M1=%0d want 10", dut.mem[1]); errors=errors+1; end
    if (pc !== 4'd8)        begin $display("FAIL pc=%0d want 8", pc); errors=errors+1; end
    if (errors == 0) $display("ALL CPU CHECKS PASSED at t=%0t (4+3+2+1=10 by loop)", $time);
    assert (errors == 0) else $error("cpu errors=%0d", errors);
    $finish;
  end
endmodule
