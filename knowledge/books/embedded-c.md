# C for embedded systems
Notes written for Bwiyando AI. Further reading: Sofie Beerens, C for Embedded Systems; the worked exercises are in art-of-c.

## Types and registers
Use stdint.h types (uint8_t, uint16_t, int32_t) because the size of int differs between chips. Hardware registers and variables changed in an interrupt must be volatile. Set a bit with |=, clear with &= ~, toggle with ^=, test with &. Do not use float where the chip has no floating point unit and speed matters: use scaled integers.

## Program structure
A microcontroller program configures clocks and pins once, then loops for ever. Never block with long delays if other work waits: use a timer tick and a state machine.

## Interrupts
Keep the interrupt handler short: read the hardware, store the value, set a flag, return. Shared data wider than the chip can read in one step needs interrupts disabled around the access. Pass bytes from an interrupt to the main loop through a ring buffer.

## Memory
Avoid malloc on small chips (fragmentation); allocate arrays at compile time. Watch stack depth: no large local arrays and no unbounded recursion. Constants marked const can stay in flash. Always check array bounds; use snprintf and fgets, never gets.

## Peripherals
GPIO needs a direction and often a pull-up. Buttons bounce: debounce them. UART needs the same baud rate on both ends and a common ground. I2C needs pull-up resistors and an address; SPI needs a chip select per device. PWM sets average power by duty cycle. An ADC reading times Vref / 2^bits gives volts. Use a watchdog to recover from a hang.

## How to debounce a button in embedded C
A mechanical button bounces for a few milliseconds. Do not use a long delay. Read it every 5 ms from a timer and accept a new value only after it has been the same for 4 readings (20 ms). Act on the change from released to pressed, not on the level, so one press counts once. See the debounce program in the library.

## Registers and bit masks
Set: REG |= (1u << n). Clear: REG &= ~(1u << n). Toggle: REG ^= (1u << n). Test: if (REG & (1u << n)). Declare hardware registers volatile so the compiler reads them every time.

## Interrupts: rules for a safe ISR
Keep it short: read the hardware, store the data, set a flag, leave. No printing and no delays. Variables shared with main must be volatile. A value wider than the processor word needs interrupts off while main copies it. Use a ring buffer for streams such as UART.

## Timers and PWM calculations
Timer tick = prescaler / clock. PWM frequency = clock / (prescaler * (top + 1)). Duty = compare / (top + 1). With a 16 MHz clock, prescaler 64 and top 255, the frequency is 976.6 Hz.

## Structuring firmware without an operating system
Use a super loop that runs tasks when their time is due: if (now - last >= period). Unsigned subtraction stays correct when the millisecond counter wraps. Model behaviour as a state machine and never block inside a task. Enable a watchdog and feed it only from the main loop.

## Saving memory and power
Use fixed width types (uint8_t, uint16_t, int32_t). Prefer integer or fixed point to float on small chips. Put constant tables in flash. Avoid malloc: use static arrays. Sleep between events and wake by interrupt; switch off unused peripherals.

## UART, I2C and SPI compared
UART: two wires, no clock, both ends agree the baud rate, point to point. I2C: two wires (SDA, SCL) with pull-ups, many devices by address, slower. SPI: four wires, one chip select per device, fastest and full duplex. Add a length and checksum to your own messages.
