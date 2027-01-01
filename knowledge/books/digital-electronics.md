# Digital electronics
Notes written for Bwiyando AI. Further reading: R. S. Sedha, A Textbook of Digital Electronics (S. Chand).

## Number systems and codes
To convert decimal to base b, divide by b repeatedly and read the remainders upwards. Binary groups of 3 give octal, groups of 4 give hexadecimal. Two's complement of a negative number: invert the bits of its size and add 1; n bits hold -2^(n-1) to 2^(n-1)-1. BCD codes each decimal digit in 4 bits. Gray code changes one bit per step: g = n XOR (n >> 1). Even parity adds a bit so the number of ones is even.

## Logic gates and Boolean algebra
AND is 1 only if all inputs are 1; OR if any is; NOT inverts; XOR if the inputs differ. NAND and NOR are universal. Laws: A + A' = 1, A.A' = 0, A + AB = A, A + A'B = A + B, and De Morgan: (AB)' = A' + B', (A+B)' = A'B'.

## Karnaugh maps
Number rows and columns in Gray order (00 01 11 10). Circle groups of 1, 2, 4 or 8 ones, as large as possible, wrapping round the edges; don't-cares may join a group. Each group keeps only the variables that stay the same inside it.

## Combinational circuits
Half adder: S = A XOR B, C = AB. Full adder: S = A XOR B XOR Cin, Cout = AB + Cin(A XOR B). Subtract by adding the two's complement. A multiplexer selects one of 2^n inputs with n select lines and can build any n-variable function. A decoder turns n bits into one of 2^n lines. An encoder does the reverse; a priority encoder settles two active inputs.

## Flip-flops, registers and counters
SR: set and reset, both active is forbidden for NOR latches. D: Q takes D at the clock edge. JK: 00 hold, 01 reset, 10 set, 11 toggle. T: toggles when T is 1. Setup and hold times around the edge must be met or the output may be metastable. A register stores n bits; a shift register moves them. A ripple counter clocks each stage from the one before (delays add up); a synchronous counter shares one clock. A mod-N counter needs ceil(log2 N) flip-flops. State machines: Moore outputs depend on the state; Mealy outputs also on the inputs.

## Logic families, memory and converters
TTL and CMOS differ in supply range, input levels, fan-out and power: check the data sheet before joining them. Unused CMOS inputs must be tied high or low. RAM loses data without power; ROM and flash keep it. A DAC of n bits has step Vref/2^n. ADC types: flash (fastest), successive approximation (general use), sigma-delta (high resolution). Sample faster than twice the highest signal frequency.

## Boolean simplification rules
A + 0 = A, A.1 = A, A + A = A, A + A' = 1, A.A' = 0. Absorption: A + A.B = A, and A + A'.B = A + B. De Morgan: (A.B)' = A' + B' and (A + B)' = A'.B'. Consensus: A.B + A'.C + B.C = A.B + A'.C.

## How to design a combinational circuit
1. Name inputs and outputs. 2. Write the truth table. 3. Simplify each output with a Karnaugh map, using don't cares. 4. Draw the gates (NAND only: AND-OR converts directly to NAND-NAND). 5. Test every input row.

## Adder and subtractor
Half adder: sum = A xor B, carry = A.B. Full adder: sum = A xor B xor Cin, Cout = A.B + Cin.(A xor B). To subtract with the same adder, xor every bit of B with a control signal M and feed M as the first carry (two's complement). Signed overflow = carry into the top bit xor carry out of it.

## Multiplexer, decoder and encoder
A 4 to 1 multiplexer selects one of four inputs with two select lines, and can realise any function of three variables by putting 0, 1, C or C' on its inputs. An n to 2^n decoder makes every minterm. A priority encoder reports the highest active input.

## How to design a sequential circuit
1. Draw the state diagram. 2. Choose state bits. 3. Write the state table (present state, input, next state, output). 4. Find flip-flop inputs from the excitation table (for D flip-flops, D = next state). 5. Check that unused states return to a valid state. Moore outputs depend on state only; Mealy outputs depend on state and input.

## Timing: setup, hold and maximum clock
Data must be stable for the setup time before the clock edge and the hold time after it. Minimum clock period = clock to Q delay + longest logic delay + setup time. Synchronise any outside signal with two flip-flops to limit metastability.

## ADC and DAC resolution
An n bit converter has 2^n levels. Step size = Vref / 2^n. A 10 bit ADC on 5 V steps by 5 / 1024 = 4.88 mV. Sample faster than twice the highest signal frequency (Nyquist) and filter above it first.
