# Circuit theory and design (used by Bwiyando AI)

## Design method
Write the requirement as numbers (supply, output, load, frequency, limits). Choose a topology. Compute each value with its formula. Round to a standard E12/E24 value. Recompute with the rounded value. Check power and voltage ratings with a margin of at least 2. Simulate. Compare the simulation with the calculation. Change one value at a time until they agree with the requirement.

## Laws
Ohm: V = I R. Power: P = V I = I^2 R = V^2/R. Kirchhoff current law: currents into a node sum to zero. Kirchhoff voltage law: voltages round a loop sum to zero. Series resistors add; parallel: 1/R = 1/R1 + 1/R2. Capacitors are the opposite. Thevenin: any linear two-terminal network is one source Vth with one resistance Rth = Vth/Isc. Superposition holds only for linear circuits. Maximum power transfers to a load equal to Rth.

## Voltage divider
Vout = Vin R2/(R1+R2), R2 to ground. A load RL is in parallel with R2: keep RL at least 10 R2 or the output falls. A divider is not a power supply; use a regulator for loads.

## RC and RL circuits (time)
Time constant tau = R C or L/R. Charging: v = Vf (1 - e^(-t/tau)); 63 % after 1 tau, 99 % after 5 tau. Discharging: v = V0 e^(-t/tau).

## Filters
RC low pass: R in series, C to ground, fc = 1/(2 pi R C), -20 dB per decade above fc. High pass: C in series, R to ground, same fc. Series RLC resonance: f0 = 1/(2 pi sqrt(L C)), Q = (1/R) sqrt(L/C), bandwidth f0/Q. Underdamped step response rings when R < 2 sqrt(L/C).

## Diodes and LEDs
Silicon diode drop about 0.7 V, Schottky 0.2 to 0.4 V, LED 1.8 to 3.3 V by colour. LED resistor R = (Vs - Vf)/I, usually I = 5 to 15 mA. Zener regulator: R = (Vin - Vz)/(Iz + Iload), keep Iz at least 5 mA, check P = Vz Iz at no load. Rectifier ripple: dV = I/(f C), with f twice the mains frequency for a bridge. A relay, motor or solenoid coil needs a flyback diode across it.

## Bipolar transistor (NPN)
Netlist order: collector base emitter. Vbe about 0.7 V. Active region Ic = beta Ib; saturation Vce about 0.2 V. Switch: choose Ib = Ic/10, Rb = (Vdrive - 0.7)/Ib. Amplifier bias: voltage divider on the base with divider current 10 Ib, emitter resistor for stability, set Vce near half the supply. gm = Ic/25 mV. Common emitter gain about -Rc/(re + RE), re = 25 mV/Ic.

## MOSFET (N channel)
Netlist order: drain gate source body. On when Vgs > Vth; for a 3.3 V microcontroller choose a logic-level part with Rds(on) given at Vgs = 2.5 V or 3.3 V. Saturation Id = (k/2)(Vgs - Vth)^2. Switch loss P = I^2 Rds(on). Add a gate resistor 100 ohm and a pull-down 10k to 100k.

## Op-amps
Ideal: no input current, and with negative feedback both inputs are at the same voltage. Non-inverting gain 1 + Rf/Rg. Inverting gain -Rf/Rin. Check gain-bandwidth, input and output range for the supply. In a netlist model an ideal op-amp as a controlled source: E1 out 0 inp inn 100k (no supply limits).

## Power
Linear regulator loss (Vin - Vout) I, becomes heat. Buck: Vout = D Vin. Boost: Vout = Vin/(1 - D). LLC and flyback converters need switching simulation and magnetics design: state what was and was not simulated. Mains voltage work needs a qualified person, isolation, fuse and enclosure.

## Netlist rules of this engine
Node 0 is ground and every node needs a DC path to it. Values: 1k, 4.7u, 100n, 2.2meg (m means milli). Sources: V1 a 0 DC 5 AC 1; PULSE(low high delay rise fall width period); SIN(offset amplitude freq). Diodes and transistors need a .model line.

## Sensors and microcontrollers
An ADC input must stay inside 0 to Vref: divide or clamp. ESP32 and most 3.3 V boards are not 5 V tolerant. Put 100 nF next to every supply pin. Long field wires need series resistance and protection diodes. Radio modules (LoRa) need their peak current from a regulator with a large capacitor. A microcontroller cannot be simulated by the analog engine: simulate its pins as sources.

## Components to consider for the founder's projects (proposals; confirm in each datasheet)
Prepaid electricity sub-meter: ESP32, an isolated energy metering module per channel, relays or contactors with flyback diode or snubber, isolated supply. Mains side needs a qualified electrician.
Solar smart irrigation: ESP32, capacitive soil moisture sensor, logic-level N-MOSFET or relay module for the pump or valve, flyback diode, 12 V battery, solar charge controller, buck converter to 5 V.
Hillside and retaining wall warning: ESP32, LoRa module, MEMS accelerometer or tilt sensor, Li-ion cell with protection and solar charger, siren driven by a MOSFET.
Small milk cooler: Peltier or compressor, MOSFET driver, temperature sensor (DS18B20 or NTC divider), fuse, battery sized from the measured current.
