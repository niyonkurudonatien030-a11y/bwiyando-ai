// Kubara HDL example: I2C write transaction (open-drain, wired-AND) master + slave.
//
// Bus model: both lines are open-drain. A device "releases" (outputs 1) or "pulls low"
// (outputs 0); the real line is the AND of all participants.  Modelled with gates so the
// low-wins rule is a real and-gate:
//     sda = m_release & s_release ;  scl = m_clkh
// No tri-state resolver is needed and the ACK the master senses is genuine bus contention.
//
// Protocol, hand-verified (7-bit addr 7'h50 + R/W=0 => first byte 8'hA0; data 8'h5C):
//   START (SDA falls while SCL high), 8 address bits MSB-first, ADDR-ACK (slave pulls
//   SDA low), 8 data bits, DATA-ACK (low), STOP (SDA rises while SCL high).
//   The slave samples SDA on each falling clock edge (data is stable then), so a byte is
//   fully captured after 8 clocks; it asserts ACK into the 9th slot when the address
//   matches 7'h50.  The TB confirms: addr_byte==A0, data_byte==5C, both ACK slots read
//   the line low, the slave recognised its address, and the bus is released after STOP.
`timescale 1ns/1ns

module i2c_slave(input sda, scl, input [6:0] myaddr,
                 output reg [7:0] addr_byte, output reg [7:0] data_byte,
                 output reg s_release, output reg addressed, output reg stopped);
  reg [7:0] shift;
  integer nbits, bytecount;
  reg last_scl, last_sda;
  reg acking;        // our own ACK pull-low is not a START (the real protocol's ambiguity)

  // ONE level-sensitive process watches both lines and classifies the transition by the
  // previous levels (START = SDA fell while SCL high, STOP = SDA rose while SCL high,
  // bit sample = SCL rose, byte commit / ACK close = SCL fell). Single writer for every
  // reg, and the open-drain conditions are detected exactly as the spec defines them.
  always @(sda or scl) begin
    if (!acking && last_scl === 1'b1 && last_sda === 1'b1 && sda === 1'b0) begin   // START
      nbits = 0; bytecount = 0; shift = 8'h0; stopped = 1'b0;
      s_release = 1'b1;
    end else if (last_scl === 1'b1 && last_sda === 1'b0 && sda === 1'b1) begin  // STOP
      stopped = 1'b1; s_release = 1'b1; nbits = 0;
    end else if (last_scl === 1'b0 && scl === 1'b1 && !stopped) begin      // rising edge
      if (nbits < 8) begin
        shift = {shift[6:0], sda};               // data is valid at the rising edge
        nbits = nbits + 1;
        if (nbits == 8) begin                    // byte received: decide the ACK
          if (bytecount == 0 && (shift >> 1) === myaddr) begin
            addressed = 1'b1;  s_release = 1'b0;  acking = 1'b1;   // hold SDA low into slot 9
          end else if (bytecount == 1 && addressed) begin
            s_release = 1'b0;  acking = 1'b1;                      // ACK the data byte
          end
        end
      end else begin
        nbits = nbits + 1;                       // slot 9 rising: the master samples our ack
      end
    end else if (last_scl === 1'b1 && scl === 1'b0 && !stopped) begin      // falling edge
      if (nbits == 9) begin                      // slot 9 closed: the byte is complete
        if (bytecount == 0) addr_byte = shift; else data_byte = shift;
        bytecount = bytecount + 1;
        shift = 8'h0; nbits = 0; s_release = 1'b1; acking = 1'b0;
      end
    end
    last_scl = scl; last_sda = sda;
  end

  initial begin
    s_release = 1'b1; nbits = 0; bytecount = 0; shift = 8'h0;
    addressed = 1'b0; stopped = 1'b0; addr_byte = 8'h0; data_byte = 8'h0;
    last_scl = 1'b1; last_sda = 1'b1; acking = 1'b0;
  end
endmodule

module tb;
  reg m_release, m_clkh;
  reg [7:0] shift_shadow;
  wire sda, scl;
  wire [7:0] addr_byte, data_byte;
  wire s_release, addressed, stopped;
  reg ack_addr_low, ack_data_low;
  integer errors;

  and bus_sda(sda, m_release, s_release);
  buf bus_scl(scl, m_clkh);

  i2c_slave slv(.sda(sda), .scl(scl), .myaddr(7'h50), .addr_byte(addr_byte),
                .data_byte(data_byte), .s_release(s_release),
                .addressed(addressed), .stopped(stopped));

  task start_bit;
    begin m_release = 1; m_clkh = 1; #6; m_release = 0; #6; m_clkh = 0; #6; end
  endtask
  task stop_bit;
    begin m_release = 0; m_clkh = 1; #6; m_release = 1; #6; end
  endtask
  task poke(input bitvalue);
    begin m_release = bitvalue; #4; m_clkh = 1; #4; m_clkh = 0; #4; end   // slave shifts on #->falling
  endtask
  task ack_slot(input sample_into_low);
    begin
      m_release = 1; #4; m_clkh = 1; #4;
      if (sda === 1'b0) begin
        if (sample_into_low == 0) ack_addr_low = 1; else ack_data_low = 1;
      end
      m_clkh = 0; #4;
    end
  endtask

  initial begin
    m_release = 1; m_clkh = 1; errors = 0;
    ack_addr_low = 0; ack_data_low = 0;
    #8;                                     // bus idle high = no START
    start_bit();
    poke(1'b1); poke(1'b0); poke(1'b1); poke(1'b0);   // A0 = 1010_0000
    poke(1'b0); poke(1'b0); poke(1'b0); poke(1'b0);
    ack_slot(0);
    poke(1'b0); poke(1'b1); poke(1'b0); poke(1'b1);   // 5C = 0101_1100
    poke(1'b1); poke(1'b1); poke(1'b0); poke(1'b0);
    ack_slot(1);
    stop_bit();
    #8;
    if (addr_byte !== 8'hA0) begin $display("FAIL addr=%h want A0", addr_byte); errors=errors+1; end
    if (data_byte !== 8'h5C) begin $display("FAIL data=%h want 5C", data_byte); errors=errors+1; end
    if (addressed !== 1'b1)  begin $display("FAIL not addressed"); errors=errors+1; end
    if (!stopped)            begin $display("FAIL STOP not seen"); errors=errors+1; end
    if (!ack_addr_low)       begin $display("FAIL addr ACK not low"); errors=errors+1; end
    if (!ack_data_low)       begin $display("FAIL data ACK not low"); errors=errors+1; end
    if (sda !== 1'b1)        begin $display("FAIL bus not released after STOP"); errors=errors+1; end
    $display("I2C: addr=%h data=%h addressed=%b stop=%b addACK=%b dataACK=%b sda=%b",
             addr_byte, data_byte, addressed, stopped, ack_addr_low, ack_data_low, sda);
    if (errors == 0) $display("ALL I2C CHECKS PASSED at t=%0t", $time);
    assert (errors == 0) else $error("i2c errors=%0d", errors);
    $finish;
  end
endmodule
