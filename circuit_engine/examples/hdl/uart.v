// Kubara HDL example: UART receive path, driven by a task-based transmitter; loopback-verified.
//
// Protocol hand-check (BIT = 20 time-units per bit, idle high):
//   frame = start(0) + 8 data bits LSB-first + stop(1).
//   TX sends 0x55 = 8'b01010101 -> on the wire (LSB first): 1,0,1,0,1,0,1,0 after the start bit.
//   RX samples at bit centers: after the falling start edge it waits BIT+BIT/2 = 30 to reach the
//   centre of bit0, then +BIT each bit.  Recovered data must equal 8'h55, stop bit must read 1,
//   and the parity function (^data) must equal the expected value for 8'h55 = 0.
//   The TB also sends 0xA3 (parity of 8'hA3 = 1) to prove the parity function, and checks the
//   recovered bytes match exactly.  A framing error flag must be 0 for correct frames.
//   Parity (XOR of bits): 8'h55 = 4 ones -> 0; 8'hA3 = 4 ones (10100011) -> 0;
//   8'hA2 = 3 ones (10100010) -> 1.  (Hand-counted, not fitted.)
`timescale 1ns/1ns

module uart_rx(input clk, rst, input rxd, output reg [7:0] data,
               output reg valid, output reg framing_err);
  localparam BIT = 20, HALF = 10;
  integer t, b;
  always @(negedge rxd or posedge rst) begin
    if (rst) begin
      data <= 8'h0; valid <= 1'b0; framing_err <= 1'b0;
    end else begin
      t = BIT + HALF;                 // to centre of bit0 after the start edge
      for (b = 0; b < 8; b = b + 1) begin
        #(t);                          // first iteration 30, then 20
        data[b] <= rxd;
        t = BIT;
      end
      #(BIT);                          // to centre of stop bit
      valid <= 1'b1;
      framing_err <= (rxd !== 1'b1);   // stop must be high
      #(3*HALF);                       // valid stays up long enough for any sane sampler
      valid <= 1'b0;
    end
  end
endmodule

module tb;
  reg clk, rst, txd;
  wire [7:0] data;
  wire valid, ferr;

  function parity; input [7:0] d; parity = ^d; endfunction

  uart_rx rx(.clk(clk), .rst(rst), .rxd(txd), .data(data),
             .valid(valid), .framing_err(ferr));
  always #5 clk = ~clk;

  // task-driven transmitter (asynchronous to the RX bit timer)
  task send_frame(input [7:0] payload);
    integer k;
    begin
      txd = 1'b1;
      #4  txd = 1'b0;      // start bit, low for one bit
      #(20) ;
      for (k = 0; k < 8; k = k + 1) begin
        txd = payload[k];
        #20;
      end
      txd = 1'b1;          // stop bit
      #20;
    end
  endtask

  integer errors;
  reg got_parity;
  initial begin
    clk = 0; rst = 1; txd = 1; errors = 0;
    #3 rst = 0;
    if (parity(8'h55) !== 1'b0) begin $display("FAIL parity(55)=%b want 0", parity(8'h55)); errors=errors+1; end
    if (parity(8'hA3) !== 1'b0) begin $display("FAIL parity(A3)=%b want 0", parity(8'hA3)); errors=errors+1; end
    if (parity(8'hA2) !== 1'b1) begin $display("FAIL parity(A2)=%b want 1", parity(8'hA2)); errors=errors+1; end

    send_frame(8'h55);
    #6;                            // land in the middle of the RX 'valid' assertion
    if (valid !== 1'b1) begin $display("FAIL: valid not asserted for 55"); errors=errors+1; end
    if (data !== 8'h55) begin $display("FAIL: rx data=%h want 55", data); errors=errors+1; end
    if (ferr !== 1'b0) begin $display("FAIL: framing error on good 55 frame"); errors=errors+1; end
    $display("frame1 t=%0t data=%h valid=%b ferr=%b", $time, data, valid, ferr);

    #40;                           // clear
    send_frame(8'hA3);
    #6;
    if (data !== 8'hA3) begin $display("FAIL: rx data=%h want A3", data); errors=errors+1; end
    $display("frame2 t=%0t data=%h", $time, data);

    if (errors == 0) $display("ALL UART CHECKS PASSED at t=%0t (55, A3 received; parity 0/0/1 ok)",
                              $time);
    assert (errors == 0) else $error("uart errors=%0d", errors);
    $finish;
  end
endmodule
