## From Zero to Silicon: the Kubara Circuits student guide, page 1: T H E S T U D E N T G U I D E · E D I T I O N V 1 .0.0
T H E S T U D E N T G U I D E · E D I T I O N V 1 .0.0

From Zero to Silicon
Learn circuits by simulating real ones — no electronics background required

The Kubara Circuits Project  December 2026

## From Zero to Silicon: the Kubara Circuits student guide, page 2: About this book — read this page first
About this book — read this page first

This book teaches electronics and circuit engineering from absolute zero, using Kubara
Circuits — a free, open studio that runs entirely on its own simulation engines. You need no
prior physics, no math beyond school algebra, and no hardware. If you can fill a kettle and
watch water flow, you already understand more about electricity than you think.

The method of this book is unusual and deliberate: every number you meet can be checked in
two independent ways — the simulator's answer, and a calculation you do yourself with a
pencil. When the two agree, you are not memorising; you are knowing. That habit — "never
trust an answer you cannot reproduce by hand" — is the single most important skill in this
book, worth more than any formula in it.

      How to use this book
      Work front to back. Each chapter ends with Carries you forward (three-line summary) and Try it
      (a ten-minute exercise on the live app). Chapters 1–2 are pure intuition; chapter 3 is where you
      simulate your first circuit. Do not skip the "by hand" boxes — they are the whole point. A
      companion glossary (Appendix A) defines every technical word the first time it appears, with a
      ⭐ marking.
What Kubara is, in one paragraph. Kubara Circuits is a browser-based engineering studio: you
draw a circuit on a schematic sheet, and it simulates how the real circuit behaves — voltages,
currents, switching, noise, heat — then turns the design into a physical printed circuit board:
placement, routing, design-rule checks, and the manufacturing files a factory needs. It also
teaches logic design (Verilog), and every part of it is honest about what is verified and what is
not. Every claim in this book matches what a standard installation of Kubara v1.0 actually
computes.

## From Zero to Silicon: the Kubara Circuits student guide, page 3: Table of contents
Table of contents

  CONTENTS

  About this book — read this page first
  Table of contents
  Chapter 1 · What electricity actually is
    Reading prefixes without fear
  Chapter 2 · The four actors, and their one law
    Power: what actually gets hot
    Carries you forward
  Chapter 3 · What "simulation" means (and what it never means)
  Chapter 4 · The studio: a guided tour
  Chapter 5 · The divider, drawn and solved
  Chapter 6 · Making it do something: LED with a ballast resistor
    Carries you forward
  Chapter 7 · The clock inside a teacup: RC timing
  Chapter 8 · The transistor: a valve you control with voltage
    Carries you forward
  Chapter 9 · Perfect parts do not exist
  Chapter 10 · Ones, zeros, and clocks — logic from scratch
  Chapter 11 · Writing logic: Verilog in an afternoon
    Carries you forward
  Chapter 12 · A board is a circuit that exists in space
  Chapter 13 · The files a factory reads (and why the audit matters)
    Carries you forward
  Chapter 14 · Noise, heat, and stress — the three background characters
  Chapter 15 · When signals become weather: lines, fields, antennas
    Carries you forward
  Chapter 16 · The whole chain in one call
  Chapter 17 · A board you understand: the smartphone reference
  Chapter 18 · The honesty habit (the book's last lesson)
    Carries you forward
  The 30-day plan (one hour a day)
  Exercises (with solutions worth attempting first)
  Appendix A · Glossary (every  ⭐ word, defined short)

## From Zero to Silicon: the Kubara Circuits student guide, page 4: Quantities and the laws they obey
  Quantities and the laws they obey
  Parts, bias, and running analyses
  Boards, factory files, and vias
  Waves, heat, materials, reliability
Appendix B · Constants you will actually use
Appendix C · Cheat sheet: run it, drive it
Appendix D · Where to go next

## From Zero to Silicon: the Kubara Circuits student guide, page 5: Part 1 · The invisible river
Part 1 · The invisible river
Chapter 1 · What electricity actually is

Imagine a water system. A pump makes pressure; a pipe carries water; a narrow constriction
resists flow. Electricity is the same story with different substances:

 Water world  Electrical world  Symbol  Unit

 Pressure difference  Voltage — the "push" between two points  V  volt (V)

 Flow rate  Current — charge flowing per second  I  ampere
                                                                                               (A)

 Constriction  Resistance — opposition to flow  R  ohm (Ω)

 Height · pressure ·  Power — energy per second turned into  P  watt (W)
 flow  heat/light/work

⭐ Voltage is always a difference between two points, like pressure is measured between
inside and outside a pipe. When a circuit says "the battery is 9 V" it means 9 volts between its
two ends. Engineers pick one point — usually the battery's negative — and call it ground (0 V),
then speak of every other point's voltage measured to ground. Ground is not special or
dangerous; it is simply "the level that we call zero", like sea level on a map.

⭐ Current is the flow of tiny charge-carriers inside the metal. One ampere is a huge river of
them; most small electronics sip at milliamperes (mA — thousandths of an amp) or
microamperes (µA — millionths). A phone charges at hundreds of mA.

        The one rule that explains almost everything: Ohm's law
        V =I ×R
        Across a resistor, the voltage needed to push a current equals the current times the resistance.
        Rearranged: I = V / R and R = V / I . Like water: push (V) = flow (I) × narrowness (R). Every
        chapter of this book uses this one line.

## From Zero to Silicon: the Kubara Circuits student guide, page 6: Reading prefixes without fear
Reading prefixes without fear
Electronics writes very small and very large numbers with Greek shorthand. Learn this table
once; you will use it daily.

  Prefix  Means  Example  In plain numbers

  M (mega)  ×1,000,000  4M7 resistor  4,700,000 Ω? No — see ⚠ below

  k (kilo)  ×1,000  2k2  2,200 Ω

  (none)  ×1  470  470 Ω

  m (milli)  ÷1,000  5mV  0.005 V

  µ (micro)  ÷1,000,000  10µF  0.00001 F

  n (nano)  ÷1,000,000,000  100n  0.0000001

  p (pico)  ÷1,000,000,000,000  22pF  0.000000000022 F

       The shorthand trap (every student hits this)
       Engineers often write the decimal point as a letter: 2k2 means 2.2 kΩ, 4n7 means 4.7 nF, 1R5
       means 1.5 Ω. The unit letter sits where the dot was, so worn labels and sloppy handwriting can't
       change the value. "M" next to a resistor value is also ambiguously mega-or-milli, so careful
       designs always write the unit: 4.7 MΩ vs 470 mΩ.

Chapter 2 · The four actors, and their one law

Every circuit in this book is built from four characters. Meet them like actors in a play:

1 · Voltage sources — the pump. A battery, a power supply, a USB socket. In schematics: a
circle, or two parallel lines (long line = +). An ideal source holds its voltage no matter what; real
sources have limits (measured in "how much current before it droops").

2 · Resistors — the constriction. Turn electricity into heat, or divide voltages. Symbol: a zigzag
or rectangle. Value in ohms. They are honest, dumb, and everywhere.

## From Zero to Silicon: the Kubara Circuits student guide, page 7: 3 · Capacitors — the tiny water tank. Two metal plates, not touching. They store
3 · Capacitors — the tiny water tank. Two metal plates, not touching. They store charge and
resist sudden voltage changes: empty ones behave briefly like a short circuit; full ones block
steady current entirely. Value in farads (µF, nF, pF). The star of every timing story, because a
capacitor filling through a resistor has a time constant τ = R × C — in one τ it reaches 63 % of
the way, in five τ it's effectively full.

                0τ  1τ  2τ  3τ  4τ  5τ

 Capacitor charging through a resistor: 1 − e^(−t/RC). Exactly one time constant τ = RC gets you 63.2% of the
                                     way; five τ is close enough to call full.

         The aha! of the century: RC time is a dial you can turn
         Change R or C, you change the clock. Same 10 kΩ + 1 µF charges in 10 ms; swap to 100 nF and it
         is 1 ms — 10× faster. Radio tuning, camera-flash charging, door-lock beeps, CPU power-good
         delays — this one knob, RC , is behind all of them.

4 · Diodes — the one-way valve. Current flows easily one way (≈ 0.6–0.7 V drop for a plain
silicon diode; LEDs ~ 1.6–3 V depending on colour), essentially none the other. LEDs (Light
Emitting Diodes) are diodes that glow; Zeners are diodes that deliberately break down at a set
reverse voltage and so hold rails still.

         KVL — the conservation rule hiding in plain sight
         ⚠ Kirchhoff's Voltage Law: walk around any loop; the pushes and drops must sum to zero. A 9
         V battery, a resistor and an LED in a loop means V(battery) = V(resistor) + V(LED). Kirchhoff's
         Current Law: at any node, current in = current out — charge doesn't pile up. These two rules
         plus Ohm's law = all of circuit analysis. Everything else in this book is choreography of these
         three lines.

## From Zero to Silicon: the Kubara Circuits student guide, page 8: Power: what actually gets hot
Power: what actually gets hot
P =V ×I  and equivalently  P = VR = I 2 × R
                                                 ​

A 1 kΩ resistor with 10 V across it dissipates 102 /1000 = 0.1 W — the same as a 100 mA current
through it (0.12 × 1000). Tiny chip resistors (size 0402) may safely burn ~1/16 W; a fat through-
hole one, ¼–1 W. When P is too high, parts don't "break the rules" — they melt. (Kubara's
Stress report computes exactly this and checks it against each package's rating.)

Carries you forward
   Voltage is a difference, current a flow, resistance a constriction: V = IR.
   Capacitors remember voltage and take time: τ = RC . Diodes are one-way valves.
   Loops sum to zero (KVL), nodes can't hoard charge (KCL), and P = V I decides what heats.

      Try it (10 minutes, no download needed)
      If a Kubara instance is reachable (your teacher will give the address, or run it locally — Appendix
      C), open Engine Lab, press Run on the RC filter example that is already typed in the editor, and
      find the node it prints at t = τ. Compute first, then compare: 10 kΩ × 1 µF = 10 ms; the output
      should show 0.632 × V(in). If your finger gives the same number as the machine, Part 1 is done
      — permanently.

Part 2 · The laboratory
Chapter 3 · What "simulation" means (and what it never means)

A circuit simulator answers the question: "if I built this exactly, what would happen?" without
building. Kubara's engine does it the same way every serious tool does:

1. Netlist — every component and every connection becomes lines of text (the app generates
   this for you when you draw; you can also write it directly).
2. MNA — Modified Nodal Analysis — turns the netlist into one large system of equations:
   KCL at every node + Ohm's law on every branch + the special behaviour of every nonlinear
   part (the diode's exponential, the transistor's square law).

## From Zero to Silicon: the Kubara Circuits student guide, page 9: 3. Solve — a Newton–Raphson iteration (make a guess, compute errors, correct, re
3. Solve — a Newton–Raphson iteration (make a guess, compute errors, correct, repeat —
   usually 3–7 passes) solves resistive networks; capacitors/inductors are handled by the
   same trick plus a marching clock ("time-step"), computing the circuit dozens of thousands
   of times, once per slice of time.

                                                                       Newton solver  ERC/DR connectivity checks
                                                                                       node voltages & currents

                                                                                                                     Waveforms · reports
                                                                                            AC small-signal

      Schematic on screen  Netlist text  MNA equation builder

                                                                                            Transient clock

    How your drawing becomes physics: the studio's own data path (each box is a real module in Kubara).

What it does well: anything expressible as these equations — divider ratios, RC clocks,
transistor amplifiers, switching converters, logic levels, tolerance spread. What it cannot
(honestly) do: replace the real world. The simulation is only as good as (a) the equations of
each part and (b) their parameters. A battery model that ignores internal resistance will happily
power an impossible design. That is why Kubara labels each product model — simulatable /
analytical / structural / experimental — and prints verification numbers next to every result. A
simulator without verification output is a wish-fulfilment machine. Kubara refuses the role,
and this book teaches you the same habit.

      The honesty contract (read once, use forever)
      In Kubara every simulation result carries a verification block — residuals (did the equations
      actually balance to ~0?), convergence (did Newton settle or give up early?), conservation
      checks (KCL, power balance), and an explicit pass/fail. If something is approximate it says so in
      words. When a tool tells you "converged: yes, KCL residual: 3×10⁻¹⁵ A" you may believe it; a bare
      number with no evidence is a claim, not a result.

## From Zero to Silicon: the Kubara Circuits student guide, page 10: Chapter 4 · The studio: a guided tour
Chapter 4 · The studio: a guided tour

Open the app (your teacher's URL, or Appendix C to run it yourself). Top row of tabs = your
workspaces:

 Screen  What you do there  Where in this
                                                                                           book

 Editor (index)  Draw the schematic: place parts, wire them, name  Ch. 5 onward
                           nets

 Engine Lab  Run analog analyses (DC · transient · AC · sweeps)  Ch. 5–7
                           and read the evidence panel

 Automation Lab  Ask "will it work across tolerances/ages/faults?" —  Ch. 8
                           studies

 HDL Lab  Digital logic: write Verilog, see waveforms  Ch. 9–10

 PCB Lab  Netlist → board → routed → fab files with audit  Ch. 11–12

 Physics / EM Lab  Heat maps, noise, mechanics, lines, antennas  Ch. 13

 Project Lab / Model  Save designs; browse the 13 subsystem models  Part 7
 Library

      Keyboard muscle memory (worth 90 seconds now)
      W → wire mode; click, click to connect two pins. Esc cancels. Delete removes the selected part.
      Double-click a part to edit its value — values accept engineering suffixes, so type 2k2 , 100n ,
       4u7 exactly as you'd say them. Right-side panels update live: netlist text, ERC findings ("power
      rail not connected", "two outputs tied together"), and a preview of generated SPICE. The most
      useful habit: watch the ERC list as you draw — it is a patient teaching assistant.

## From Zero to Silicon: the Kubara Circuits student guide, page 11: Part 3 · Your first circuit
Part 3 · Your first circuit
Chapter 5 · The divider, drawn and solved

We build the most educational circuit that exists: two resistors in series across a 9 V battery.
Tap the middle point — that's the output. Classic divider:

      By hand, before any software
      R_top = 2 kΩ (from +9 V down to the OUT node), R_bot = 1 kΩ (OUT to 0 V). Same current flows
      through both (KCL, nothing else to share with). Loop: 9 = I(2k + 1k), so I = 3 mA; then VOUT =
                                                                                                 ​

                                                           Rbot  1
      I × 1 k = 3 V. Or the memorised ratio: Vout = Vin  = 9 × = 3 V.
                                                                 ​

                                                        Rtop + Rbot  3
                                               ​  ​  ​  ​

                                                             ​  ​

Netlist view (the same thing as text) — open Netlist tab and you'll find exactly the grammar of
chapter 3:

  * voltage divider - the first circuit
  V1 IN 0 DC 9
  R1 IN OUT 2k
  R2 OUT 0 1k
  .op
  .end

Read it like a sentence per line: name, nodes it touches, what it is. V1 IN 0 DC 9 = source
named V1 between net IN (1st) and net 0 (2nd), holding 9 volts DC. Components are typed by
their first letter: R, C, L, D (diode), Q (transistor), V/I (sources). .op = "solve the steady DC
state"; .end = end of file. That's genuinely the entire language for most of Part 3.

Press Run (DC). Engine Lab answers:

 Engine says  You check by hand

 V(IN)=9.000000  it's the source

 V(OUT)=3.000000  KVL ✓ (chapter 2)

 I through both = 3.000 mA  9/3k ✓ KCL ✓

 P(R1)=0.018 W, P(R2)=0.009 W  I 2 R and V 2 /R agree ✓

They match — and the numbers are exactly yours, not approximately. (Kubara prints "matrix
size, residuals ~1e-15 A, converged: yes".) When simulator and pencil disagree, one of you is
wrong — and the way to find out which is to write out both methods and compare, which is
what professionals do under time pressure too.

## From Zero to Silicon: the Kubara Circuits student guide, page 12: Chapter 6 · Making it do something: LED with a ballast resistor
Chapter 6 · Making it do something: LED with a ballast resistor

An LED wants ~2 V and is fragile; direct 9 V across it releases the magic smoke. The fix is a
resistor in series so current is chosen, not begged:

              Vsupply −VLED
Rballast =  = 9−2
                              0.02 = 350 Ω
                    ​  ​

       ​

                  ILED  ​
                                ​  ​

A standard value nearby (330 Ω) gives ≈ 21 mA — 21 mA light and 117 mW of heat safely
inside a ¼ W part (P: chapter 2). Simulate it: Kubara's diode model with IS=1e-18 N=1.0 lands
NODEA at ≈2.1 V and the loop current where the pencil said — try R1 VBAT LEDA 330 + D1
LEDA 0 MODEL + .model MODEL D(IS=1e-18 N=1) and compare.

           Common traps in chapters 5–6 exercise
           (1) Forgetting a ground path: a divider with no connection to 0 V between the source's two pins
           leaves the whole circuit "floating" (Kubara says so in words, not silently). (2) Dividing by zero
           current: a series resistor alone fixes current only if the device's I–V curve exists — model the
           LED as an LED, not a resistor. (3) Unit slips: 470 Ω for 470 kΩ means 1000× more current than
           the plan. Sanity check by predicting current before running: Ohm's law, one line. (4) Trusting the
           part: real LEDs vary, real resistors are ±5–20% — which is exactly why Part 5 exists.

Carries you forward
    The netlist is a sentence per component; the schematic is the same sentence in pictures.
    Every result must be re-derivable by pencil (KVL loop, KCL node, Ohm, P=VI — that's all).
    Choosing a value = designing current, voltage and heat together.

           Try it
           Change R1 to 20 kΩ, R2 stays 1 kΩ. Predict V(out) before you press Run: 9 × 1/21 = 0.43 V.
           Confirm; then ask why is the divider useless here for power, fine for signals? (Hint: connect a 1
           kΩ "load" from OUT to ground by simulation — the answer is called stiffness: a divider needs its
           current ≫ the load's.)

## From Zero to Silicon: the Kubara Circuits student guide, page 13: Part 4 · Time and gain
Part 4 · Time and gain
Chapter 7 · The clock inside a teacup: RC timing

Capacitors make time. Switch a 5 V step onto R=10 kΩ feeding C=1 µF to ground and the node
climbs as v(t) = 5 (1 − e−t/RC ), with τ = RC = 10 ms.

      By hand — three points you can always check
      At t = 1 µs: 0.5 % → 25 mV. At t = 10 ms (=1τ): 63.2 % → 3.16 V. At t = 46 ms: 99 % → 4.95 V. If a
      simulator shows the divider-like instant 5 V it forgot the capacitor exists; if it says 3.16 V at 10
      ms, your pencil and its matrices agree.

Run it a step at a time in Engine Lab → Transient: tstop 100m , tstep 1m , probe V(OUT) .
Read three things off the panel like an expert: the curve (shape = physics), the verification
(converged? charge conserved? steps accepted?) and the final row (settled at 4.99+ V). When
the curve looks wrong, the verification explains where.

Real uses within reach already: camera-flash recharge, debounce of a button (100 nF + 10 kΩ
≈ 1 ms "ignore the bounce"), reset delay after power-on, LED soft-start, and the timers behind
chimes. And the same τ tells you the filter story: a divider whose output has a capacitor resists
change fast ⇒ low-pass filtering — the sine-wave cousin appears in any AC analysis: the −3
dB frequency f3dB =  (for 10 kΩ/100 nF → 159 Hz — audible range; run AC sweep and
                      2πRC
                   ​  ​

read the corner off the plot).

Chapter 8 · The transistor: a valve you control with voltage

The transistor is electronics' lever: a small electrical signal controls a large one. Two
personalities:

   Switch (saturation/cutoff) — base-emitter voltage above ≈0.7 V: current flows
   collector→emitter (with a limit); below: essentially none. Everything digital (Part 6) is this,
   done a billion times with nanometre levers called MOSFETs: gate above ⇒ ON.

## From Zero to Silicon: the Kubara Circuits student guide, page 14: Amplifier (active region) — collector current responds exponentially (BJT) or qu
   Amplifier (active region) — collector current responds exponentially (BJT) or quadratically
   (MOS) to its control voltage. A whisper at the base, a shout at the collector; a resistor turns
   the shout back into voltage (again V = IR) and you have gain. Kubara's BJT gain example:
   common-emitter stage, simulated gain ≈ −117 (minus = inverted): 10 mV in, ~1.2 V out.

       Why the exponential matters (intuition anchor)
       BJT: IC = IS eVBE /VT with VT = 26 mV at room temperature. Sixty mV more between base-emitter
                ​  ​
                        ​  ​

                                  ​

       multiplies current ×10. Tiny voltage, enormous control — that's why one junction is a perfect
       temperature sensor and a perfect amplifier, and also why bias points drift with heat… which is
       precisely what the electrothermal example in Kubara shows you: bias the same circuit at 27 °C
       and 85 °C in one click and watch gain and operating point move (the heat chapter of Part 8 does
       the same for a chip on a PCB).

Build the classic one-transistor amplifier (Engine Lab has it as an example file): 25 µA base
bias from the supply via 330 kΩ, 2.2 kΩ collector, coupling caps 10 µF. Check by hand: IC ≈  ​

βIB = 200 × 25 μA = 5 mA ⇒ VOU T = VCC − IC RC = 10 − 11 — negative?! Impossible ⇒ the
   ​  ​  ​  ​  ​

transistor sat saturated; good intuition saves you from believing the plot. Raise the base
resistor — find mid-rail bias yourself in five runs. It's a game: KVL+KCL tell you what is
reachable.

Carries you forward
   RC = adjustable time (charging) and frequency (filters): same τ in two costumes.
   Transistor = voltage-controlled valve: switch (0/1 world) or amplifier (exponential world).
   When the hand-calc says "impossible", the answer that looks converged is the wrong one.

       Try it
       Engine Lab → the file 03-bjt-amplifier.cir . Sweep RIN (the 330 kΩ) by editing it to 1 MΩ
       and rerun: is the transistor now more or less saturated? Predict with IB = (V − 0.7)/R before you
                                                                              ​

       press Run.

Part 5 · It must work in reality: tolerances and
studies
Chapter 9 · Perfect parts do not exist

Buy a 2 kΩ 5% resistor and it may be 1.90–2.10 kΩ; capacitors ±10–20%; transistors' gain
spread ×2; every part drifts with temperature. Engineering is not designing one circuit but
proving a region of circuits all work. The Automation Lab lives for this.

## From Zero to Silicon: the Kubara Circuits student guide, page 15: Corners. Worst case over tolerance: for 9 V, Ra=2k±10%, Rb=1k±10%, the OUT extre
Corners. Worst case over tolerance: for 9 V, Ra=2k±10%, Rb=1k±10%, the OUT extremes are
            0.9
min = 9 ⋅ 2.2+0.9 = 2.903 and max = 3.223 V — Kubara prints exactly these corner values next to
                  ​

its sensitivity ranking (which part dominates: Rb — check by hand: doubling its error doubles
the band, halving Ra's… yes, Rb owns the range).

                      ±2%  ±5%  ±10%  ±20%

 A ±10% tolerance band shrinks yield as spec tightens (same design, Monte-Carlo style reasoning — Kubara's
            MC study reports these numbers after you run them; the point is the shape, not one bar).

Monte Carlo. Roll thousands of dice: sample every part within its tolerance (Gaussian or
uniform — stated), simulate, histogram. "Yield = 87 % inside spec over 200 samples, seed
20261230" is a reproducible experiment — same seed = same answer, so a classmate re-runs
it and calls you out if it's wrong. That's scientific method in a tool.

Stress & reliability. Every part gets a V/I/P row checked against its package rating with
derating (never 100% of rating at the edge of life); reliability then aggregates part-count failure
rates and prints the honesty caveat — these are educational handbook figures, not a
qualification. Read the units: a FIT is one failure per billion device-hours; Kubara prints both FIT
and failures/10⁶ h (a 1000× confusion this project actually caught and fixed once in real life —
read the v0.10 story in its release notes; it's a perfect warning label).

         The most professional sentence in electronics
         "Works at nominal" means nothing. Ask: worst corner? over temperature? with ±10%
         capacitors? after 5 years of drift? — The Automation Lab is the habit made clickable.

## From Zero to Silicon: the Kubara Circuits student guide, page 16: Part 6 · The digital world
Part 6 · The digital world
Chapter 10 · Ones, zeros, and clocks — logic from scratch

Digital electronics survives noise by agreeing: above ~3 V is "1", below ~1.5 V is "0", in
between is nobody's business. Once levels are chosen, every chaotic analog truth collapses
into clean yes/no — and yes/no can be designed like language.

Three words build all computers (truth tables you must own by heart):

 A  B  AND (both)  OR (either)  NOT A

 0  0  0  0  1

 0  1  0  1  1

 1  0  0  1  0

 1  1  1  1  0

From these: XOR ("different?") makes adders; NAND alone is functionally complete — the
entire processor you're reading this on is NAND-shaped cells repeated. Binary counts like
odometers: 0, 1, 10, 11, 100…; 4 bits reach 15; 8 bits (a byte) reach 255 — which is why a "0–
255" brightness control really describes a voltage the DAC turns back analog.

The clock is the metronome every digital circuit dances to: ~100 million ticks a second in a
phone's small cores. On each tick, registers (flip-flops — the memory cells built from gates) all
look at their inputs at once. This is the deep trick that makes billion-transistor machines
deterministic: no analog timing races inside the tick boundary; design the tick wide enough for
the slowest path (in nanoseconds: 1/f ; 25 MHz → 40 ns per tick, and every chain of gates
must settle in much less).

## From Zero to Silicon: the Kubara Circuits student guide, page 17: Chapter 11 · Writing logic: Verilog in an afternoon
Chapter 11 · Writing logic: Verilog in an afternoon

HDLab teaches logic by making you write a machine, then run its clock in your browser.
Verilog describes hardware (parallel structures) not procedures (sequential code). One
complete, honest starter:

  // 4-bit counter that rolls over — HDL Lab example, self-checking
  module counter (input wire clk, input wire rst, output reg [3:0] q);
    always @(posedge clk or posedge rst)  // "on every rising tick, or on reset"
      if (rst) q <= 4'd0;  // reset wins: q = 0
      else  q <= q + 4'd1;  // else count up, roll over at 15
  endmodule

Read each line as a device: module … endmodule draws a box with pins; always @(posedge
clk) places a flip-flop; q <= q + 1 wires its input to "q plus one". RTL (register-transfer
level) simply means: registers separated by combinational logic, which is literally chapter 10's
flip-flops.

HDL Lab runs event-driven simulation — the same semantics real commercial simulators use
(truncated non-blocking assignments, x unknowns that propagate, delta cycles per tick) and
ships eight self-checking examples (gates → counter → PWM → SRAM + CPU → UART → SPI
→ I²C). The CPU is the showpiece: an 8-bit machine, its tiny instruction set, running a program
and printing time_ticks ; every test asserts the computed answer, not a canned waveform —
when it prints CPU example PASS , a byte-order fetch-decode- execute pipeline worked on
your screen, cycle by cycle.

       Why students learn Verilog before they meet a wire (and why that's fine)
       Hardware description is closer to blueprint grammar than programming: modules instantiate
       each other like schematic symbols, and time exists outside the code, in always @(posedge) .
       The HDL Lab's waveform viewer (VCD + inline SVG) shows why: parallel signals on a shared
       timeline — the one picture no software debugger ever needed. Then Mixed-Signal mode
       stitches HDL into the analog world: a PWM block toggling a real RC filter, seeing the ripples, the
       inverter non-idealities — the same co-simulation bridge FPGAs and ASIC teams use, at toy
       scale.

       The three digital bugs that catch every beginner
       (1) Blocking vs non-blocking: inside clocked blocks use q <= q + 1; , never = — with = , a
       chain of flip-flops collapses into one (all assignments race "immediately"). Try it in HDL Lab: the
       4-bit counter's waveform will show a single bit moving. (2) Missing reset: state machines power
       up in random states; every design needs the rst pin wired. (3) Forgotten x : uninitialised and
       conflicting drivers become x , which poisons everything it touches (and truthfully should —
       real silicon glitches too; simulators that hide it lie to you).

## From Zero to Silicon: the Kubara Circuits student guide, page 18: Carries you forward
Carries you forward
   Binary + thresholds turn analog chaos into language; AND/OR/NOT (or just NAND) say
   everything.
   The clock is agreement: everything samples on the tick; the slowest path sets the tick rate.
   Verilog = blueprint grammar; watch x and reset, and the waveforms will narrate the
   design.

      Try it
      HDL Lab → open pwm.v . It generates a square wave whose duty cycle is an input. Sweep duty
      in the controls and (in Mixed-Signal) watch the PWM drive an RC load: at 50% the averaged
      output = half supply (averaging ≈ PWM dimming for LEDs — your phone's screen brightness
      does exactly this).

Part 7 · From idea to object: the printed board
Chapter 12 · A board is a circuit that exists in space

Until now circuits lived on paper. A printed circuit board gives them a body: copper traces
instead of wires, pads instead of connection dots, a soldermask that makes only the metal you
want exposed. The PCB Lab takes the exact netlist of your schematic and walks you through
the four physical decisions:

1. Footprints — every part gets a landing pattern. The same 100 nF capacitor can be a 0402
   fleck (0.4×0.2 mm!) or a radial can with 5 mm legs. Pick wrong and it simply cannot be
   soldered. The lab auto-suggests (SOIC, QFN, 0402/0603, through-hole, USB, microSD…)
   and shows the pad geometry — check against a real datasheet once to learn the language
   fully.
2. Placement — before routing: keep hot parts apart (thermal chapter's friend), keep
   decoupling capacitors kissing their chip's power pin (a centimetre of extra trace is extra
   inductance doing radio at 100 MHz), group signal chains left→right like the schematic
   reads.
3. Routing — copper wires with rules: width = current capacity (I ≈ 35 × mil width × oz, a fat
   20 mil ≈ 1 A on 1 oz outer); high-speed pairs stay coupled; never let a trace cross another
   on the same layer — it either uses the second layer ("goes under a via") or isn't allowed.
   Kubara's A* router finds the paths and marks every un-routable net honestly rather than
   silently dropping it.

## From Zero to Silicon: the Kubara Circuits student guide, page 19: 4. Checks (DRC) — the design-rule check is the board's grammar police: minimum t
4. Checks (DRC) — the design-rule check is the board's grammar police: minimum trace gap
   (manufacturing's isolation), ring-around-via, acid traps, silk over pads, courtyard overlaps…
   A clean board says DRC: 0 violations (cleared) . A red one is not "almost": every
   violation is a possible factory scrap or a field failure.

                                                        Router A* both layers
                                                                                                                                        Re-parse audit:
      Netlist from schematic  Footprints + placement  DRC clean?  clear  Gerber RS-274X + drill files  Manufacture
                                                                                                                                     files→nets→DRC again
                                                              violations

     The board path in PCB Lab — each arrow is a button, each box a file you can actually open on your
                                                                                machine.

Chapter 13 · The files a factory reads (and why the audit matters)

You send the board house a handful of plain-text images: copper layers (Gerber X2),
soldermask, silkscreen, paste (stencil for reflow), the drill/excellon file, and the stackup. They
laminate copper-clad fibreglass, print, etch, drill, plate, mask, print legend — your text files
become geometry. Any ambiguity = their interpretation.

Kubara's point of pride, and a lesson bigger than the tool: its Gerber/drill writers are audited,
not eyeballed. The pipeline writes RS-274X, then re-parses its own output with an independent
reader, reconstructs nets from the flashed pads and drilled holes, and re-runs connectivity
checks on the reconstructed board — if a pad were misplaced, dropped, or a drill offset, the
audit catches it and says so. The board that ships is the board that was checked.

       Say it with me
       A file you have not read back is a claim, not a fact. The same discipline — write, parse back,
       compare intent — is exactly how you should review your own simulation: don't just generate
       answers, re-check which question was actually asked. This habit has saved professional teams
       entire re-spins; it costs a for loop.

Carries you forward
   A board is schematic + feet: footprint, position, trace, rules — space is the new equation.
   Trace widths carry currents, gaps carry voltage, vias change layers; DRC encodes the
   factory's physics.

## From Zero to Silicon: the Kubara Circuits student guide, page 20: Outputs deserve an audit loop: the machine re-reads what the machine wrote.
   Outputs deserve an audit loop: the machine re-reads what the machine wrote.

      Try it
      PCB Lab → take the demo board (divider + LED + passives), press Route, then open the Gerber
      tab. Count copper flashes by eye vs the netlist's pads; then press Audit and watch it declare the
      round-trip verified. That was your first tapeout-grade act.

Part 8 · The universe the circuit lives in
Chapter 14 · Noise, heat, and stress — the three background
characters

Noise: even a perfect resistor at rest hums. Thermal noise density =  4kT R volts per √Hz; a
                                                                                      ​

capacitor-bounded band gives the beautiful anchor  kT /C — for C = 1 µF, exactly 64.4 nV.
                                                                    ​

Physics Lab prints that anchor first because a result you cannot reproduce from constants is
not believable yet. Why care? Your audio preamp's floor, your camera's grain, your sensor's
resolution: everything is a noise budget, and kT /C is the tax collector. Switch-capacitor
circuits pay it once per sample; oversampling and filtering claw it back.

Heat: every watt is rent due. Physics Lab's 2-D solver takes a board outline, put heat sources
where parts live, set copper spreading and ambient, and paints you a heat map — then reports
worst-case temperatures with a hand-checkable anchor (its 1-D wall test matches L2 /8α to
~1%). Read heat maps like weather: gradients are flux, flat spots are insulation, copper pours
are rivers carrying heat away. The design lesson repeats across the book: parts don't fail at 70
°C — they fail at 70 °C after ten years (Arrhenius intuition: ~half-life halves per +10..20 °C).

      Where beginners under-estimate heat
      The chip that datasheets say handles 150 °C junction dies at board 60 °C because its junction-
      to-ambient θ (120 °C/W for a small SOIC — check the numbers!) means 100 mW already lifts it
      12 °C over ambient. P = V²/R, ΔT = P·θ. Two lines. Run the tool, then run the pencil; the tool
      catches your arithmetic, the pencil catches the tool's assumptions.

Mechanics: boards bend, chips crack at 75 MPa-ish (silicon), your bracket must carry its own
weight. Physics Lab's cantilever beam computes deflection = F3EI
                                                              L
                                                                 and stress σ = btF2L/6 —
                                                                             ​  ​

anchored against hand calcs (its 1.25 mm/75 MPa test case). Why circuits care: a 34-gram
module on a 30 mm arm in a vibrating enclosure is a fatigue story; thermal expansion is the
same forces, slower, hotter.

## From Zero to Silicon: the Kubara Circuits student guide, page 21: Chapter 15 · When signals become weather: lines, fields, antennas
Chapter 15 · When signals become weather: lines, fields, antennas

Above ~10 MHz (or thin traces, or fast edges) wires stop being wires: a 10 ns edge occupies
~1.5 m of FR-4 trace. The signal is a wave travelling a structure — and waves reflect, couple,
radiate.

       Transmission-line intuition in one lunch
       A trace has impedance Z0 (typ. 50 Ω single-ended): the ratio the wave "feels", set by geometry
                                  ​

       + dielectric — for a microstrip over ground at εr=4, 50 Ω lands near 0.18 mm (Kubara's
       Hammerstad solver prints the width and the check both ways). End the line in 50 Ω and the
       wave drinks silently. End it open/short and it reflects with coefficient Γ = (Z_L−Z_0)/(Z_L+Z_0):
       open → +1, short → −1. A mismatches cascade is a ladder of bounces the EM Lab solves
       exactly (its pinned series: 4/3 → 8/9 → 28/27 at Γ=−1/3 … each term hand-multiplicable).
       Ringing you've seen on cheap scopes is the ladder.

Crosstalk: parallel traces trade energy (NEXT/FEXT). Treat it as weather, not algebra: longer
parallel run = more; ground between = less; slower edge = less (dV/dt drives it). Decoupling at
high speed is geometry: 10 nF near 200 MHz with 2 nH of via inductance is worse than
nothing — loop inductance L ≈ μ0 ℓ ln(…) per length (the EM Lab's loop calculator computes
                                        ​

≈41.8 nH for a 10×10 cm square loop — you can verify against Rosa's published formula,
which this project did, to 3 digits).

Antennas: a trace or wire becomes a listener when its length approaches λ/4 (at 2.45 GHz,
λ/4 = 3.06 cm — the sticker antenna inside every phone). EM Lab's free-space path loss:
20 log10( 4πdf
       ​
            c
               ) (−48 dBm at 1 m at 2.45 GHz… run it, then check with your phone's Wi-Fi bars —
                ​

the curve matches, and now the curve has a name).

Carries you forward
   Noise floor (√kT/C), heat (P·θ), stress (FL/bt²) are budgets, not mysteries — each has a
   one-line anchor.
   Fast signals are waves on structures: Z0, reflections Γ, bounces, coupled crosstalk.
   Geometry is performance: a via is an inductor; a trace is an antenna; a plane is a mirror.

       Try it
       EM Lab → Transmission line: set a 10 cm microstrip, 50 Ω target, read the width, then terminate
       100 Ω and watch the bounce ladder converge to 1 V for a 1 V incident… slowly. Then run
       Antenna: 2.45 GHz, 3 cm monopole — check the HPBW readout ≈78–85° matches a real
       datasheet pattern you'll find online. Two tools, one physics.

## From Zero to Silicon: the Kubara Circuits student guide, page 22: Part 9 · All at once: the pipeline and a real (toy-
Part 9 · All at once: the pipeline and a real (toy-
scale) product
Chapter 16 · The whole chain in one call

Everything so far was one discipline per chapter. Real design runs them in a chain — and
Kubara accepts the chain as a single command:

  python3 -m kubara.integrate \
    --project kubara/reference/smartphone.py --out build/artifacts/

                                                                                                                                   Gerber + drill → re-parse
         schematic + netlist  DC · AC · transient studies  audit

                                                                 tolerance · corners · MC ·  footprints → place → route →
                                                                      stress · reliability  DRC

      Verilog: PWM/counter logic  mixed-signal co-sim  acceptance ledger →
                                                                                                                                   heat map from P·θ budget
                                                                                                                                                               report.json + report.md

  The one-call pipeline: any block may be edited, the chain re-runs and every stage re-checks (acceptance
    harness 16 PASS / 6 LIMITED / 0 FAIL — LIMITED always means 'stated approximation', never silence).

The reference pipeline (all 3 s, every number published): analog bias chain studied across
corners → HDL PWM verified against its own waveform → co-simulated through the RC it
drives → PCB routed and DRC-clean → Gerber audit round-trips → heat map confirms worst
junction 72.4 °C at 55 °C ambient → acceptance prints each stage's evidence. This is what
"end-to-end" means: not more features — the same honest numbers surviving handoff.

Chapter 17 · A board you understand: the smartphone reference

The project is a toy-scale smartphone mainboard: LDO from USB 5 V → 2.8 V rail, MCU
(sleep/active/idle), PWM dimming an LED backlight through an RC, SRAM, UART/SPI/I²C
buses, battery charger + fuel-gauge resistor ladder, USB and micro-SD connectors, a 3 cm
2.45 GHz antenna. The entire chain above runs on it. One line, four layers verified: USB ID
divider → 2.8875 V — hand-compute (100 k/47 k divider rule, chapter 5's trick) and meet the

machine. When your first project's numbers agree with your pencil four layers deep (schematic
→ tolerance → board → physics), you have, concretely and provably, learned electrical
engineering. A semester in one repo.

## From Zero to Silicon: the Kubara Circuits student guide, page 23: Chapter 18 · The honesty habit (the book's last lesson)
Chapter 18 · The honesty habit (the book's last lesson)

Kubara ships a document listing what it has not verified — buck transient models
"EXPERIMENTAL", crosstalk direction calibration "OPEN", storage = browser-local, tests run in
a Node DOM harness not a real browser. The strongest version of any tool is the one that
admits its edges, because that is when you know which edges to check yourself. The
engineering world is vast; every honest map shrinks the terrifying part to a known, testable list,
which then shrinks further. Your portfolio should look like this: proven core, visible edges,
nothing hidden.

Carries you forward
   One command ≠ one step: each link passed evidence to the next, and any link you edit re-
   earned it.
   Learn by rebuilding the reference: delete one part, predict the chain's answer, re-run.
   Publish your limits like the project's docs do — it's what makes experts read what you write.

## From Zero to Silicon: the Kubara Circuits student guide, page 24: Practice path
Practice path
The 30-day plan (one hour a day)

 Days  Do  Finish line

 1–3  Parts 1–2 only. Water table, prefixes, Ohm. Exercises below,  Divider by hand, 2
        pencil first.  ways right

 4–7  Ch. 5–7 on the live app: divider → LED ballast → RC  A flashing-LED design
        transient & its τ check  you predicted exactly

 8–10  Ch. 4 again — but now the evidence panel: run every  Explain what
        analysis on the same RC, read verification lines  "converged + residual
                                                                       1e-14" permits you to
                                                                       believe

 11–  Automation Lab: corner on your LED design (worst-case I),  A one-page "does it
 14  MC with a chosen seed, stress report  survive?" memo with
                                                                       numbers

 15–  Ch. 10–11 HDL: gate truth-tables → counter → PWM (write  A counter whose
 18  the counter yourself; diff vs example)  waveform you
                                                                       predicted tick by tick

 19–  PCB Lab: full path on your divider+LED design; open each  Your first taped-out-
 22  Gerber in text (grep! count flashes). Run Audit  ready files + the
                                                                       audit's "VERIFIED"

 23–  Physics/EM: decoupling loop inductance of your own board  A one-page "weather
 25  loop; a heat map; a 50 Ω line; free-space-loss vs Wi-Fi  report" for your board
        bars

 26–  Run the integration example ( kubara.integrate ), read  The pipeline as your
 27  report.md, then edit one value and watch which downstream  own chain, one knob
        blocks move  at a time

 28–  Final project: a Morse-beacon blinker: LDO from 9 V  A project you can
 30  battery, RC timing (Hz-ish), NAND gates (or HDL) as  defend, end to end, on
        oscillator+counter driving an LED — all layers. Write its  paper
        BUILD_STATE.md yourself: verified numbers, admitted gaps.

## From Zero to Silicon: the Kubara Circuits student guide, page 25: Exercises (with solutions worth attempting first)
Exercises (with solutions worth attempting first)

    E1 · divider load
    9 V, Rtop=1 kΩ, Rbot=2 kΩ → unloaded Vout? Then a 2 kΩ meter across the output (meter =
    resistor!): what does it read before you run it?

    E2 · ballast power
    5 V, LED 2 V @ 15 mA: find the resistor standard value you'd pick, and its power. Now if the LED
    were red (1.8 V) instead of blue (3.0 V), power goes up which direction — did you think before
    calculating? (Answers: R=3V/15mA=200→220 Ω, P=45 mW fine at ¼W; drop=3.2V→213 mW
    higher, closer to edge.)

    E3 · timing design
    Design a ~1 s soft-start with two standard values (any RC pair, prefer ≤100 µF and choose
    E24s). State your τ; verify at 1τ and 5τ in Engine Lab.

    E4 · corner by logic
    A divider sets 3.0 V nominal from 5 V; both resistors ±10%. Without arithmetic: which direction
    does V_out worst-case move if R_top is +10% and R_bot is −10%? (Down — both conspire.
    Extremes 2.65–3.28 V: compute exactly and confirm.)

    E5 · reflection read
    Z0=50 Ω line incident 1 V step, open end: Γ, first and second bounce level at the open end, and
    the final value? (Γ=+1; 1→2→… decays only if there is loss/mismatch cascade; single open = flat
    2 V latched — then try the ladder tool.)

## From Zero to Silicon: the Kubara Circuits student guide, page 26: Appendix A · Glossary (every ⭐ word, defined short)
Appendix A · Glossary (every  ⭐ word, defined short)
Quantities and the laws they obey

 Term  Definition a beginner should keep

 ⭐ Analog  Signals continuous in voltage — sound, dimmers, the world itself

 ⭐ Digital  Signals forced into 1 levels by thresholds — language built on analog

 ⭐ Ground  The node everyone agrees to call 0 V — a map datum, not a drain

 ⭐ Net  One electrically-connected island of copper; a name for a shared node

 Voltage V  Energy per coulomb — pressure; always a difference

 Current I  Coulombs per second — the flow rate

 Resistance R  Ω = V per 1 A of flow

 Conductance G  1/R, siemens — used by MNA

 Power P  V·I watts — the rate of energy conversion (usually to heat)

 Node voltage  Voltage of a net measured to the chosen ground

 Mesh/loop  A closed walk; KVL says its voltage sum = 0

 Branch  Component between two nodes — carries exactly one current

 DC  Constant-in-time solution (steady state) = .op

 AC analysis  Small sine-sweep gain/phase (frequency response), linearised

 Transient  Stepping through time on a clock (tstep/tstop)

 Time constant τ  RC (or L/R): 63.2% of the way in one τ — the universe's default pace

 Cut-off corner f₋₃dB  1/(2πRC): where a filter drops to 0.707 amplitude

 Impedance Z  Frequency-dependent V/I (resistor=R, cap=1/jωC, inductor=jωL)

## From Zero to Silicon: the Kubara Circuits student guide, page 27: Parts, bias, and running analyses
Parts, bias, and running analyses

 Term  Definition a beginner should keep

 Decoupling cap  Local charge reservoir keeping a chip's supply from sagging

 Bypass cap  Same idea, shunting AC noise off a pin (emitter/source)

 Pull-up / pull-down  A resistor giving an input a default decision

 Floating node  With no resistive path to anywhere — voltage is undefined, pick it

 Bias  Setting the transistor's DC operating point before the signal arrives

 Saturation  BJT fully on (V_CE ≈ 0.1 V); also MOSFET "ohmic" region

 Cutoff  Fully off (only leakage)

 Active region  The amplifier zone — controlled current source

 β (hFE)  BJT current gain, collector/base ratio (spreads ×2+ across parts)

 V_T  25.85 mV at room temp — the thermal voltage in diode/BJT equations

 MOSFET  Voltage-controlled switch (gate insulated): the digital workhorse

 Logic level thresholds  Voltage bands mapping a noisy line to a clean 0/1

 Flip-flop  One bit of memory — changes only on clock edge

 Setup / hold  Times data must be stable around the tick: the clock rate's source

 Netlist  Machine-readable text of a schematic

 Schematic  Diagram version, same data

 ERC / DRC  Electrical / drawing-rule automatic checks

 SPICE  The netlist language ancestor; Kubara reads a usable subset

## From Zero to Silicon: the Kubara Circuits student guide, page 28: Boards, factory files, and vias
Boards, factory files, and vias

 Term  Definition a beginner should keep

 MNA  The equation system (KCL + branch laws) — simulator's heart

 Residual  How unsatisfied the equations are: trust only ≪ solution scale

 Convergence (Newton)  Error →0 each guess; failure reads like a cliff, never clean

 Monte Carlo  Draw components from tolerance distributions many times →
                             yield %

 Worst-case corners  Hand-picked extreme ± deviations → guaranteed range bounds

 E-series values  Standard numbers parts come in (E24: …100, 110, 120…):
                             design within

 Soldermask / silkscreen /  Green skin / printed legend / steel-stencil openings for solder
 paste

 Via  Drilled plated hole connecting copper layers

 Copper weight (oz)  Trace thickness (1 oz ≈ 35 µm) — current capacity lever

 Gerber RS-274X (.gbr)  Image layers the fab's plotters follow

 Excellon (.drl/.xln)  Drill program: hole positions + sizes

 Stackup  The layer cake: thickness, material, copper on each layer

 Z0 characteristic  V/I ratio a wave experiences on a uniform line
 impedance

 Γ reflection coeff.  (Z_L−Z_0)/(Z_L+Z_0): fraction of a wave bouncing back

 VSWR  Standing-wave ratio: 1 matched, ∞ dead open/short

 Skin effect  AC crowds surface: R rises ~√f — why RF wire is plated, not
                             solid

 Crosstalk NEXT/FEXT  Coupling measured at far/near end — a weather forecast

 Return current  AC's loop path mirror (prefers inductance minimum → under
                             traces!)

## From Zero to Silicon: the Kubara Circuits student guide, page 29: Waves, heat, materials, reliability
Waves, heat, materials, reliability

 Term  Definition a beginner should keep

 Ground bounce  The "ground" node wiggling with shared current — real RF killer

 Loop area × dI/dt  Radiated emission law #1: small loops are quiet, wide loops
                          broadcast

 Ladder / bounce series  Γ terms summed as voltage reflections — a converging ladder

 HPBW  Half-power beam width: an antenna's ~ −3 dB fan angle

 ISM 2.45 / λ/4  The Wi-Fi band; 3 cm whip = quarter wave (a real antenna fits a
 monopole  phone!)

 dBm  Power vs 1 mW — the native speaker's unit (-48 dBm = ~16 pW…)

 εr (Dk)  Relative permittibility: 4.3–4.6 typical FR-4; slows light ÷√εr

 Loss tangent (Df)  Heating fraction of dielectric — speed's second tax

 k  Boltzmann: 1.380649e-23 J/K

 q  Electron charge: 1.602176634e-19 C

 μ0 / ε0 / c  Vacuum permeability/permittivity/speed of light — geometry's
                          constants

 θ_JA / θ_JC  °C/W: junction-to-amb / junction-to-case heat gradients

 FIT / MTBF  Failures per device-hour (×1e9) / mean time between failures

 Derating  Running parts below max on purpose: lifetime's cheapest insurance

 Cantilever / fatigue  Beam from fixed end; crack growth cycle-by-cycle — vibration kills

 CTE  Expansion per °C: silicon 2.6, FR-4 14+ ppm/K — the mismatch war

## From Zero to Silicon: the Kubara Circuits student guide, page 30: Appendix B · Constants you will actually use
Appendix B · Constants you will actually use

 Name  Value  Used for

 k (Boltzmann)  1.380649×10⁻²³ J/K  4kT R, kT/C, diode VT  ​

 q (electron)  1.602176634×10⁻¹⁹ C  V_T = kT/q = 25.85 mV (27
                                                                 °C)

 c (light)  2.998×10⁸ m/s  λ = c/f; FSPL

 ε₀  8.854×10⁻¹² F/m  capacitance, fields

 μ₀  4π×10⁻⁷ H/m  loop inductance; Rosa's
                                                                 formula

 Silicon θ  150 °C typical max junction  every thermal budget

 FR-4 εr  ≈4.4 (signal speed ×0.476c)  trace delay/inches ≈ 180 ps

 Copper  1 oz = 35 µm ≈ 0.5 mΩ/□; melt far above  trace widths; fusing
                  solder

 Solder  ~180–220 °C reflow  heat stress windows

 Water  1 m head ≈ 9.8 kPa "volts"  intuition only — it really
 analogy  works

Appendix C · Cheat sheet: run it, drive it

Getting the studio (either way — this book works identically):

  # Local (Python 3.11+, FastAPI + uvicorn)
  cd kubara-1.0.0 && pip install -r requirements.txt
  python3 -m uvicorn backend.main:app --port 8080
  # browser → http://127.0.0.1:8080 (tabs: editor, engine, automation, hdl, pcb,
  physics, em)

Cloud: your course's URL (e.g. a Render instance of the same version). Everything else:
 scripts/ = same engines headless ( run_engine.py , run_automation.py , run_hdl.py ,

 run_pcb.py , run_physics.py , run_em.py ); APIs: REST under /api/... ( POST

## From Zero to Silicon: the Kubara Circuits student guide, page 31: /api/engine/solve , /api/automation/studies , /api/hdl/run , /api/pcb/* ,
/api/engine/solve , /api/automation/studies , /api/hdl/run , /api/pcb/* ,

 /api/physics/* , /api/em/* , one-shot pipeline POST /api/pipeline/run ). Health:
 /api/health reports version + which engines loaded.

Netlist commands worth memorising (all of them, honestly): .op solve DC · .dc SRC
start stop step sweep a source · .ac LIN|OCT|DEC pts f1 f2 frequency sweep · .tran

tstep tstop [ic] transient · .options … knobs · .model NAME D(...)  / NPN(...)  /
 PMOS(...)  part definitions · .probe /print selections vary by wrapper — in Kubara the
analysis is chosen in UI or script args and the netlist stays clean.

Sanity checklist before believing any simulation (the professional's 30 seconds): units on
every input → a known limit (τ, divider ratio, kT/C…) checked independently → energy balance
(P source ≈ Σ P sinks) → verification block green → "what question did the tool actually
answer?" — then it's yours.

Appendix D · Where to go next

   Inside the repo (best second book): docs/ — GETTING_STARTED · HDL.md · PCB.md ·
   PHYSICS.md · EM.md · VERIFICATION.md · ACCEPTANCE.md · BUILD_STATE.md (the
   honesty ledger) · CHANGELOG.md. Reading tests is faster than papers: 500+ hand-
   anchored tests in tests/ .
   Real-world bridge: any SPICE (ngspice/LTspice) — the language matches; the habit
   carries. Then the classics for theory: The Art of Electronics (Horowitz & Hill), Sedra & Smith
   for microelectronics, High Speed Digital Design (Johnson & Graham) after Ch. 15, Ultras for
   EMC gravity; for logic any RISC-V + Verilog course — HDL Lab was the runway.
   Your first real hardware: a phone-charger + one LED + one ballast resistor — compute
   every number again (USB data-line dividers!), then build it, then measure with a multimeter,
   then meet the machine, your pencil… and reality, at the same number. That handshake is
   what you're training, forever.

      One last line for the road
      You now own the chain: pencil predicts, machine computes, evidence closes both, files earn an
      audit, limits get published. That order — predict, compute, verify, disclose — works on a divider
      and it works on a career. Build something small and real this week; sign your name to its errors;
      and keep it honest end to end.
