// Kubara HDL example: SPI mode-0 master + slave, full-duplex byte swap, hand-verified.
//
// Mode 0: clock idles low; sample on rising, drive on falling; MSB first.
// Hand calculation for the exchanged bytes:
//   master -> slave : 0x2D = 8'b00101101  (MOSI presents 0,0,1,0,1,1,0,1)
//   slave  -> master: 0x9E = 8'b10011110  (MISO emits       1,0,0,1,1,1,1,0)
//   After 8 rising edges the master must have assembled 8'h9E and the slave 8'h2D.
//
// The slave is one clocked process (not two writers to a reg): on the falling edge of
// csn it parallel-loads tx into its shift register; while csn is low it shifts on every
// rising edge, emitting the MSB on miso and capturing mosi into rx.  That distinguishes
// "transfer just started" from "a bit clocked" using the live sclk level, exactly as a
// real gated-load slave does.
`timescale 1ns/1ns

module spi_slave(input sclk, csn, mosi, input [7:0] tx,
                 output reg [7:0] rx, output miso);
  reg [7:0] sreg;
  assign miso = sreg[7];
  initial sreg = tx;                          // idle value before the first frame
  always @(negedge csn or posedge sclk) begin
    if (sclk === 1'b1 && csn === 1'b0) begin  // a rising bit-clock during a transfer
      sreg <= {sreg[6:0], 1'b0};
      rx   <= {rx[6:0], mosi};
    end else begin                            // csn just fell: parallel load
      sreg <= tx;
      rx   <= 8'h00;
    end
  end
endmodule

module tb;
  reg sclk, csn, mosi;
  reg [7:0] master_rx, sb;
  wire miso;
  wire [7:0] slave_rx;
  integer k, errors;
  localparam M2S = 8'h2D, S2M = 8'h9E;

  spi_slave sl(.sclk(sclk), .csn(csn), .mosi(mosi), .tx(S2M),
               .rx(slave_rx), .miso(miso));

  initial begin
    sclk = 0; csn = 1; mosi = 1; master_rx = 8'h0; errors = 0;
    #4;
    csn = 0;                                  // assert chip-select -> slave loads S2M
    #4;                                       // miso now shows the MSB (1)
    sb = M2S;
    for (k = 0; k < 8; k = k + 1) begin
      mosi = sb[7];                           // master drives MSB first on the falling edge
      #4 sclk = 1;                            // rising edge: slave shifts, master samples
      master_rx = {master_rx[6:0], miso};
      #4 sclk = 0;
      sb = {sb[6:0], 1'b0};
    end
    #4 csn = 1;
    $display("SPI swap: master_rx=%h (want %h) slave_rx=%h (want %h)",
             master_rx, S2M, slave_rx, M2S);
    if (master_rx !== S2M) begin $display("FAIL master got %h", master_rx); errors=errors+1; end
    if (slave_rx !== M2S) begin $display("FAIL slave got %h", slave_rx); errors=errors+1; end
    if (errors == 0) $display("ALL SPI CHECKS PASSED at t=%0t", $time);
    assert (errors == 0) else $error("spi errors=%0d", errors);
    $finish;
  end
endmodule
