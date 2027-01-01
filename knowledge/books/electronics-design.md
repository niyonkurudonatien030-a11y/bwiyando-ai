# Practical electronic circuit design (Bwiyando notes)

## Voltage divider and loading
Vout = Vin * R2 / (R1 + R2). The load sits in parallel with R2, so keep the load at least ten times R2. Thevenin view: source Vout behind R1 parallel R2.

## RC filters and time constant
tau = R * C. A step reaches 63% in one tau and about 99% in five. Cutoff frequency f = 1 / (2 * pi * R * C), where the output is 0.707 of the input (-3 dB). A first order filter falls 20 dB per decade. Each stage should be driven by a much lower impedance than its own.

## Rectifier and power supply ripple
A full wave bridge gives a peak of about 1.41 * Vrms - 1.4 V. Ripple is about I / (f_ripple * C), with f_ripple twice the mains frequency (100 Hz on 50 Hz mains). Check the capacitor voltage rating, the diode surge current and a fuse. Work on mains only with supervision.

## Transistor as a switch
Drive it hard into saturation: base current about load current / 10. Rb = (Vdrive - 0.7) / Ib. Put a diode across a relay or motor coil, reverse biased, to catch the inductive kick. For large loads use a logic level MOSFET with a gate resistor and a pull-down.

## How to design a common emitter amplifier
1. Choose the collector current, for example 1 mA. 2. Set VE near 1 V for stability. 3. Rc so the collector sits midway between VE and the supply. 4. Re = VE / Ic. 5. Base divider gives VE + 0.65 V, with divider current about ten times the base current. Gain is about -Rc / (re + unbypassed Re), where re = 25 mV / Ic.

## Emitter follower
Gain just under 1, high input impedance (about beta * Re) and low output impedance. Use it as a buffer between a weak source and a heavy load.

## How to design an op amp circuit
Golden rules with negative feedback: the inputs draw almost no current and the output moves until both inputs are at the same voltage. Inverting gain = -Rf / Rin. Non-inverting gain = 1 + Rf / Rg. Check the limits: gain bandwidth product, slew rate (needed = 2 * pi * f * Vpeak), offset, input and output voltage range.

## Comparator and hysteresis
A comparator without feedback chatters on a noisy slow signal. Positive feedback makes two thresholds (a Schmitt trigger). Many comparators have open collector outputs and need a pull-up.

## Voltage regulators and heat
Linear: simple and quiet, dissipates (Vin - Vout) * I. Switching (buck or boost): efficient but noisier. Junction temperature = ambient + power * thermal resistance; add a heat sink when that approaches the rating.

## Noise and good layout
Put a 100 nF capacitor at every chip supply pin. Keep high current and signal returns apart, with short loops and a solid ground. Resistor noise voltage = sqrt(4 * k * T * R * bandwidth). Filter to only the bandwidth you need.

## Debugging a circuit
Check supply and ground first, then DC voltages at every node against your calculation, then follow the signal stage by stage with an oscilloscope. Use a times ten probe with a short ground lead.
