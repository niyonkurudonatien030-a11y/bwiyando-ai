## The Science Inside Kubara Circuits (Donatien), page 1: The Science Inside
The Science Inside
Kubara Circuits
Physics, mathematics, computing and standards,
traced from theory to code to screen

For electronics and telecommunication students
With notes on culture, environment and Africa

Donatien
University of Rwanda, College of Science and Technology
First edition, 2026 • Based on Kubara Circuits v0.14.0

## The Science Inside Kubara Circuits (Donatien), page 2: About this book
 About this book
 © 2026 Donatien. Kubara Circuits source code is released under the MIT License, © 2026
 Kubara Circuits contributors.

 This book explains the main theories used in Kubara Circuits v0.14.0. Each entry gives the
 idea in simple words, the rule or equation, the function in the code, one place that calls it
 and the button on screen. It selects the main ideas and does not list every function.

 How to read the code. Excerpts are copied from the source, with docstrings removed. Long
 functions are cut after 16 lines and long lines are shortened with “…”. They show how the
 app works and are not stand-alone programs. Equations are the textbook forms; the code
 often adds safeguards and extra terms.

 What was checked. On this version the reference suite passed 115 cases and 435 checks.
 Unit tests: 380 passed, 12 skipped, 8 could not run because FastAPI was not installed.
 Screenshots were taken with the Python backend off, so they show where buttons are, not
 results.

 Limits. This is a learning tool. It is not a certified design, safety or reliability tool. “Africa
 link” lines are study ideas, not features or tested field results.

The Science Inside Kubara Circuits  2

## The Science Inside Kubara Circuits (Donatien), page 3: Contents
 Contents

 About this book  2

 1. How the app is built  6

    Object-oriented idea: every part is an object . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 6

    Main editor  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .6

 2. Units and circuit laws  7

    Engineering notation (SI prefixes)  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .7

    Ohm's law . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 7

    Capacitor law . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 8

    Inductor law . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 8

    Mutual induction (transformer) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 8

    Controlled sources . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 9

    Kirchhoff's current law  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . .9

    Conservation of power (Tellegen) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 9

 3. Solving the circuit: linear algebra  11

    Modified nodal analysis and sparse LU  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 11

    DC operating point (Newton-Raphson)  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 11

    Automatic derivatives (dual numbers) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 12

    Eigenvalues (power iteration) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 12

 4. Semiconductors and device physics  13

    Shockley diode equation . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 13

    Bipolar transistor model . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 13

    MOSFET model  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 14

    Junction capacitance . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 14

    Temperature dependence . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 15

 5. Time, frequency and signals  16

    Numerical integration in time . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 16

    AC small-signal analysis . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 16

    Fast Fourier transform . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 17

    Total harmonic distortion  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 17

    Root finding (Brent) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 18

    Simpson's rule . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 18

    Least squares regression . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 19

The Science Inside Kubara Circuits  3

## The Science Inside Kubara Circuits (Donatien), page 4: 6. Heat, noise and mechanics 20
 6. Heat, noise and mechanics  20

    Thermal resistance and capacitance . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 20

    Heat conduction on a grid . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 20

    Electronic noise  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 21

    Cantilever beam bending  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 21

    Euler buckling . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 22

    Thermal stress . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 22

 7. Transmission lines, antennas and electromagnetics  23

    Standing wave ratio . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 23

    Microstrip effective permittivity . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 23

    L matching network . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 23

    Butterworth filter  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 24

    Bounce diagram . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 24

    Touchstone file format . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 25

    Coupled lines (even and odd modes) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 25

    Friis free-space path loss  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 26

    Loop inductance . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 26

    Biot-Savart law . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 27

    Skin depth . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 27

    Laplace equation (field solver) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 27

    Rise-time budget . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 28

 8. Digital logic and hardware languages  29

    Boolean logic gates . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 29

    Quine-McCluskey minimisation  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 29

    Four-state logic  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 30

    Lexical analysis of Verilog . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 30

    Elaboration (IEEE 1364 style) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 30

    Value Change Dump (VCD)  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 31

 9. Making a board: standards and algorithms  32

    Stripline impedance (IPC-2141) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 32

    A* path search . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 32

    Design rule check  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 33

    Gerber (RS-274X)  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 33

    Excellon drill file . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 34

The Science Inside Kubara Circuits  4

## The Science Inside Kubara Circuits (Donatien), page 5: 10. Design quality: statistics and reliability 35
 10. Design quality: statistics and reliability  35

    Sensitivity analysis . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 35

    Worst-case analysis  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 35

    Monte Carlo method . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 36

    Nelder-Mead optimisation . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 36

    Fault injection . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 37

    Preferred values (IEC 60063)  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 37

    Part-count reliability . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 38

    Power stress and derating . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 38

    Battery runtime (Peukert style) . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 39

    Link budget  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 39

 11. Computer science that holds it together  40

    Graph theory: union-find nets . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 40

    Electrical rule check . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 40

 12. Where the buttons are  41

 13. Sound technology for Africa: culture and environment  45

    Start with listening . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

    Design for repair . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

    Use energy with care . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

    Reduce e-waste . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

    Sound and heritage  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

    Respect radio and safety rules . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

    Four small projects . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 45

 14. Standards, constants and what is still open  46

    Referred to in the code . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 46

    File formats  . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 46

    Not yet in this version . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 46

    A study method . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . . 46

The Science Inside Kubara Circuits  5

## The Science Inside Kubara Circuits (Donatien), page 6: 1. How the app is built
 1. How the app is built
 A button on a page sends data to an API route. The route calls the kubara Python engine,
 and the result returns to the page. Logic Lab and parts of the main editor work inside the
 browser.

  Screen (HTML + JavaScript) → API (backend/*.py) → Engine (kubara/)

 Object-oriented idea: every part is an object
 Classes such as Resistor, Capacitor and Diode each know how to add, or “stamp”, their own
 equations into the shared matrix. The solver can treat them in the same way. This is
 polymorphism.

 Main editor
 The editor on the home page builds its netlist in engine.js (makeNetlist) and runs from the
 Run button in app.js. In v0.14 it gives each part two terminals, so it cannot yet wire every
 transistor or IC pin.

 Figure 9. Main editor. 1: Run.

The Science Inside Kubara Circuits  6

## The Science Inside Kubara Circuits (Donatien), page 7: 2. Units and circuit laws
 2. Units and circuit laws
 Every circuit answer starts with a number that has a unit, then obeys a few conservation
 laws.

 Engineering notation (SI prefixes)
 Turns text such as 4k7 or 10n into a plain number. SPICE reads m as milli and meg as mega.

  k = 10^3, m = 10^-3, u = 10^-6, n = 10^-9

 In code: kubara/core/units.py, line 70: parse_value
  def parse_value(token: str | float | int, *, name: str = "value") -> float:
      if isinstance(token, (int, float)):
          return float(token)
      text = str(token).strip().replace("_", "").replace(" ", "")
      if not text:
          raise UnitError(f"{name}: empty value")
      pure = _PURE.match(text)
      if pure:
          return float(text)
      match = re.match(rf"^(?P<head>{_NUMBER})(?P<tail>.*)$", text)
      if not match:
          raise UnitError(f"{name}: '{token}' is not an engineering value")
      head, tail = match.group("head"), match.group("tail")
      if tail and tail.lower() in _UNITS and tail.lower() not in {k.lower() for k, _ in _SCA …
          # "5ohm", "10mil": a plain unit word with no scale letter
          return float(head)
      # … function continues

 One place it is called: backend/automation_api.py, line 51
  nominal = parse_value(entry["nominal"])

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Ohm's law
 Current through a resistor grows in step with the voltage across it.

  I = V / R = G V

 In code: kubara/circuit/devices.py, line 229: Resistor.stamp
      def stamp(self, system) -> None:
          stamp_branch(system, self.nodes[0], self.nodes[1], self.conductance, 0.0)

 One place it is called: kubara/circuit/devices.py, line 125
  self.stamp(system)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: Size every LED resistor in a village lamp with this before soldering.

The Science Inside Kubara Circuits  7

## The Science Inside Kubara Circuits (Donatien), page 8: Capacitor law
 Capacitor law
 A capacitor resists a sudden change of voltage. It stores energy in an electric field.

  i = C dv/dt ; W = C v^2 / 2

 In code: kubara/circuit/devices.py, line 315: Capacitor.stamp_transient
      def stamp_transient(self, system, x, h, method) -> None:
          p, n = self.nodes
          # _h/_method must be latched *before* stamping: save_state() below rebuilds the
          # branch current from the same quadrature, and if it used a stale step size the
          # history would be inconsistent with the integration that produced the point --
          # a wrong-but-smooth waveform, which is the worst kind of simulator bug.
          self._h, self._method = h, method
          g, c = self._branch(system, x, h, method)
          stamp_branch(system, p, n, g, c)

 One place it is called: kubara/circuit/sim.py, line 209
  element.stamp_transient(system, x, h, method)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Inductor law
 An inductor resists a sudden change of current. It stores energy in a magnetic field.

  v = L di/dt ; W = L i^2 / 2

 In code: kubara/circuit/devices.py, line 526: Inductor.stamp_transient
      def stamp_transient(self, system, x, h, method) -> None:
          r_eq, e_hist = self._voltage_equation(system, h, method)
          self._row_eq(system, r_eq, e_hist)
          self._stamp_mutual_columns(system, h, method)
          self._kcl(system)

 One place it is called: kubara/circuit/sim.py, line 209
  element.stamp_transient(system, x, h, method)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Mutual induction (transformer)
 Changing current in one coil makes voltage in a nearby coil.

  M = k sqrt(L1 L2), with -1 <= k <= 1

 In code: kubara/circuit/devices.py, line 604: coupled_inductors
  def coupled_inductors(l1: Inductor, l2: Inductor, coupling: float) -> None:
      if not math.isfinite(coupling) or not -1.0 <= coupling <= 1.0:
          raise TopologyError(
              f"coupling coefficient must be within [-1, 1] (got {coupling}): |k| > 1 makes …
              "inductance matrix indefinite, i.e. an energy source rather than a transformer")
      if l1 is l2:
          raise TopologyError(f"{l1.name}: cannot couple an inductor to itself")
      for host, other in ((l1, l2), (l2, l1)):
          for existing, _k in host.coupling:
              if existing is other:
                   raise TopologyError(
                       f"{host.name} and {other.name} already have a coupling coefficient")
          host.coupling.append((other, coupling))

 One place it is called: kubara/netlist/parser.py, line 278
  coupled_inductors(ia, ib, k)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: Transformers sit in grid and solar inverter supplies.

The Science Inside Kubara Circuits  8

## The Science Inside Kubara Circuits (Donatien), page 9: Controlled sources
 Controlled sources
 A source whose output is set by a voltage or current elsewhere. It is the core of amplifier
 models.

  Vout = gain x Vcontrol

 In code: kubara/circuit/devices.py, line 990: VCVS.stamp
      def stamp(self, system) -> None:
          p, n, cp, cn = [*self.nodes, *self.ctrl]
          row = self.row
          if p:
              system.add(p, row, -1.0)
              system.add(row, p, 1.0)
          if n:
              system.add(n, row, 1.0)
              system.add(row, n, -1.0)
          if cp:
              system.add(row, cp, -self.mu)
          if cn:
              system.add(row, cn, self.mu)

 One place it is called: kubara/circuit/devices.py, line 125
  self.stamp(system)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Kirchhoff's current law
 Current entering a node equals current leaving it. The app uses this to check its own answer.

  sum of I at a node = 0

 In code: kubara/circuit/mna.py, line 147: MNASystem.kcl_residual
      def kcl_residual(self, x: list, elements: Iterable) -> float:
          imbalance = [0.0] * (self.node_count + 1)
          for el in elements:
              for term in kcl_terms(el, x):
                  node, current = term
                  if node:
                      imbalance[node] += current
          return max((abs(v) for v in imbalance[1:]), default=0.0)

 One place it is called: kubara/circuit/dc.py, line 306
  kcl = prepared.kcl_residual(x)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Conservation of power (Tellegen)
 Power delivered by sources equals power taken by the other parts.

  sum of v_k i_k = 0

The Science Inside Kubara Circuits  9

## The Science Inside Kubara Circuits (Donatien), page 10: In code: kubara/circuit/sim.py, line 553: power_balance
 In code: kubara/circuit/sim.py, line 553: power_balance
  def power_balance(prepared: PreparedCircuit, x: list) -> dict:
      generated: list[tuple[str, float]] = []
      absorbed: list[tuple[str, float]] = []
      total = 0.0
      delivered = 0.0
      for element in prepared.circuit.elements:
          report = element.terminal_report(x)
          power = report.get("p")
          if power is None:
              continue
          total += power
          delivered += -power if power < 0 else 0.0
          if power < -1e-15:
              generated.append((element.name, -power))
          elif power > 1e-15:
              absorbed.append((element.name, power))
      # … function continues

 One place it is called: kubara/engine.py, line 130
  balance = power_balance(prepared, solution.x)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: The same bookkeeping helps you budget a small solar system.

The Science Inside Kubara Circuits  10

## The Science Inside Kubara Circuits (Donatien), page 11: 3. Solving the circuit: linear algebra
 3. Solving the circuit: linear algebra
 The app writes all circuit laws as one matrix equation and solves it.

 Modified nodal analysis and sparse LU
 Unknowns are node voltages and some branch currents. Most matrix entries are zero, so LU
 factorisation can skip them.

  A x = z ; A = L U

 In code: kubara/math/sparse.py, line 157: SparseLU.factor
      def factor(self) -> "SparseLU":
          n = self.n
          if self.A.cols != n:
              raise LinearAlgebraError("sparse LU requires a square matrix")
          # Dual views of the working matrix. Right-looking LU must read *row j*
          # (to obtain U) and *column j* (to obtain L) at every step, and it writes
          # into the trailing submatrix, so keeping both orientations updated is
          # what buys the O(1) row interchange: entries stay keyed by their
          # ORIGINAL row index and ``p`` / ``ipos`` provide the permutation.
          R: list[dict[int, object]] = [dict() for _ in range(n)]
          C: list[dict[int, object]] = [dict() for _ in range(n)]
          for (r, c), v in self.A._sym.items():
              R[r][c] = v
              C[c][r] = v
          p = list(range(n))  # position -> original row
          ipos = list(range(n))  # original row -> position
      # … function continues

 One place it is called: kubara/math/sparse.py, line 288
  return SparseLU(matrix, drop=drop).factor().solve(b)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: Efficient solving lets modest computers do real engineering.

 DC operating point (Newton-Raphson)
 Guess, linearise, solve, and repeat until the guess stops moving. Extra aids are used only
 when needed.

  x(n+1) = x(n) - F(x(n)) / F'(x(n))

 In code: kubara/circuit/dc.py, line 126: DCSolver.solve
      def solve(self, x0: list | None = None) -> DCResult:
          prepared = self.prepared
          x = list(x0) if x0 is not None else [0.0] * prepared.size
          trace: list[IterationRecord] = []
          found = self._newton(x, trace=trace, strategy="newton")
          if found is not None:
              return self._finish(found[0], trace, "newton", found[1])
          for stage in range(self.max_gmin()):
              gmin = 10.0 ** (-2 - stage)
              found = self._newton(x if stage == 0 else [0.0] * len(x), trace=trace,
                                   strategy=f"newton+gmin={gmin:.0e}", gmin=gmin)
              if found is None:
                  continue
              x = found[0]
              settled = self._newton(found[0], trace=trace, strategy="newton(after gmin)")
              if settled is not None:
      # … function continues

 One place it is called: kubara/circuit/sweep.py, line 83
  solution = solver.solve(previous)

The Science Inside Kubara Circuits  11

## The Science Inside Kubara Circuits (Donatien), page 12: On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Automatic derivatives (dual numbers)
 Each number carries its own slope, so device slopes are not typed by hand.

  f(a + b e) = f(a) + f'(a) b e

 In code: kubara/math/dual.py, line 247: dexp
  def dexp(value: float, grad: tuple) -> Dual:
      return Dual(value, grad)

 One place it is called: no direct call found in the engine, backend or scripts.
 On screen: no dedicated button for this function was identified.

 Eigenvalues (power iteration)
 Repeatedly multiply a vector by a matrix to find its strongest direction. Useful as a stability
 screen.

  A v = lambda v

 In code: kubara/math/eigen.py, line 87: power_iteration
  def power_iteration(a: list[list[float]], *, iterations: int = 400, tol: float = 1e-12):
      n = len(a)
      v = [1.0 / math.sqrt(n)] * n
      value = 0.0
      for _ in range(iterations):
          w = [sum(a[i][j] * v[j] for j in range(n)) for i in range(n)]
          norm = _norm(w)
          if norm == 0:
              return 0.0, v
          v = [c / norm for c in w]
          if abs(norm - value) < tol * max(1.0, norm):
              return norm, v
          value = norm
      return value, v

 One place it is called: no direct call found in the engine, backend or scripts.
 On screen: no dedicated button for this function was identified.

The Science Inside Kubara Circuits  12

## The Science Inside Kubara Circuits (Donatien), page 13: 4. Semiconductors and device physics
 4. Semiconductors and device physics
 Diodes and transistors are not straight lines. These equations bend them.

 Shockley diode equation
 Current rises exponentially with forward voltage and is tiny in reverse.

  I = IS (e^(V / (N Vt)) - 1)

 In code: kubara/circuit/semiconductors.py, line 236: Diode.branch
      def branch(self, vd: float) -> tuple[float, float]:
          e, de = exp_clamped(vd / self.n_vt)
          current = self.is_ * (e - 1.0)
          conductance = self.is_ * de / self.n_vt
          if self.bv and vd < -self.bv:
              # Reverse breakdown. Sign matters: the current must go negative (cathode to a …
              # a flipped sign still satisfies KCL, so the solver converges happily while the
              # "Zener" clamps to the wrong rail -- which is what the reference case catches.
              #
              # Shape: exponential beyond the knee rather than a straight conductance, becau …
              # linear BV/IBV branch has ~5 kiloohm dynamic resistance and never behaves lik …
              # clamp. With slope voltage N*Vt the knee resistance is N*Vt/IBV (tens of ohm …
              # 1 mA), which is the order real Zeners exhibit. Value and slope are continuo …
              # vd = -BV by construction (the exponential starts at zero there).
              slope_voltage = max(self.n_vt, 1e-9)
              gv = self.ibv / slope_voltage
      # … function continues

 One place it is called: kubara/circuit/semiconductors.py, line 273
  i, g = self.branch(vd)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: LEDs replace kerosene light and last far longer than filament lamps.

 Bipolar transistor model
 A small base current controls a larger collector current, described with two coupled
 junctions.

  IC is about beta x IB in the active region

 In code: kubara/circuit/semiconductors.py, line 515: BJT.currents
      def currents(self, vbe: float, vbc: float) -> tuple[float, float, float, float, float, …
          e1, d1 = exp_clamped(vbe / self.nf_vt)
          e2, d2 = exp_clamped(vbc / self.nr_vt)
          vce = vbe - vbc
          af = max(1.0 + vce / self.vaf, 1e-6) if self.vaf else 1.0
          ar = max(1.0 - vce / self.var, 1e-6) if self.var else 1.0
          i_f = self.is_ * (e1 - 1.0) * af
          i_r = self.is_ * (e2 - 1.0) * ar
          dif_dbe = self.is_ * d1 / self.nf_vt * af + (self.is_ * (e1 - 1.0) / self.vaf if s …
          dif_dbc = -(self.is_ * (e1 - 1.0) / self.vaf) if self.vaf else 0.0
          dir_dbc = self.is_ * d2 / self.nr_vt * ar - (self.is_ * (e2 - 1.0) / self.var if s …
          dir_dbe = (self.is_ * (e2 - 1.0) / self.var) if self.var else 0.0
          e_ne, d_ne = exp_clamped(vbe / self.ne_vt)
          e_nc, d_nc = exp_clamped(vbc / self.nc_vt)
          i_lbe = self.ise * (e_ne - 1.0)
          i_lbc = self.isc * (e_nc - 1.0)
      # … function continues

 One place it is called: kubara/circuit/semiconductors.py, line 729
  ic, ib, dic_dbe, dic_dbc, dib_dbe, dib_dbc = self.currents(vbe, vbc)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

The Science Inside Kubara Circuits  13

## The Science Inside Kubara Circuits (Donatien), page 14: MOSFET model
 MOSFET model
 Gate voltage controls a channel between drain and source. No gate current flows in steady
 DC.

  ID = (K/2)(VGS - VT)^2 (saturation, ideal form)

 In code: kubara/circuit/semiconductors.py, line 949: MOSFET.branch
      def branch(self, vgs: float, vds: float, vbs: float) -> dict:
          vt, dvt_dvbs = self.threshold(vbs)
          vgt = vgs - vt
          lam = 1.0 + self.lambda_ * vds
          dlam = self.lambda_
          if self.theta:
              denom = 1.0 + self.theta * max(vgt, 0.0)
              mob, dmob = 1.0 / denom, -self.theta / (denom * denom)
          else:
              mob, dmob = 1.0, 0.0
          k = 0.5 * self.kp * self.wl
          if vgt <= 0.0:
              n_vt = self.vt_thermal * (1.0 + abs(dvt_dvbs))
              e, de = exp_clamped(vgt / n_vt)
              id_ = self.is_sub * e * lam
              gm = self.is_sub * de / n_vt * lam
      # … function continues

 One place it is called: kubara/circuit/semiconductors.py, line 1173
  t = self.branch(vgs, vds, vbs)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: MOSFETs switch power in pumps and charge controllers.

 Junction capacitance
 A reverse-biased PN junction acts as a capacitor whose value changes with voltage.

  Cj = CJO / (1 - V/phi)^m

 In code: kubara/physics/junction.py, line 93: depletion_capacitance
  def depletion_capacitance(v: float, cjo: float, phi: float, m: float, fc: float) -> float:
      if not cjo or phi <= 0.0:
          return 0.0
      if not (0.0 <= m <= 1.0) or not (0.0 < fc <= 0.9999):
          raise ValueError(f"junction capacitance needs 0<=M<=1 and 0<FC<=0.9999 (got {m}, { …
      phi = max(phi, 1e-6)
      knee = phi * (1.0 - fc)
      if v <= knee:
          return cjo * max(1.0 - v / phi, RADICAND_FLOOR) ** (-m)
      f = max(fc, RADICAND_FLOOR)
      return cjo * f ** (-m) + cjo * m / phi * f ** (-m - 1.0) * (v - knee)

 One place it is called: kubara/verify/references_charge.py, line 679 (in a verification test)
  reference = depletion_capacitance(v, cjo, phi, m, fc)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

The Science Inside Kubara Circuits  14

## The Science Inside Kubara Circuits (Donatien), page 15: Temperature dependence
 Temperature dependence
 Heat changes leakage current strongly, so a circuit can behave differently in a hot room.

  IS grows with T through e^(-Eg q / k T)

 In code: kubara/physics/temperature.py, line 156: saturation_current
  def saturation_current(is_nom: float, temperature_k: float, emission: float,
                         tnom_k: float = T_NOMINAL_K, eg_v: float = EG_SILICON_V,
                         xti: float = 3.0) -> float:
      if not is_nom:
          return 0.0
      n = max(emission, 1e-6)
      theta = ratio(temperature_k, tnom_k)
      vt0, vtt = vthermal(tnom_k), vthermal(temperature_k)
      exponent = (eg_v / n) * (1.0 / vt0 - 1.0 / vtt)
      if exponent > 700.0:  # exp() would overflow; keep it finite and r …
          exponent = 700.0
      return is_nom * (theta ** (xti / n)) * math.exp(exponent)

 One place it is called: kubara/circuit/semiconductors.py, line 218
  self.is_ = tp.saturation_current(p("IS") * self.area, t, p("N"), tnom, self.eg, p("XTI"))

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: Outdoor equipment must be designed for heat.

The Science Inside Kubara Circuits  15

## The Science Inside Kubara Circuits (Donatien), page 16: 5. Time, frequency and signals
 5. Time, frequency and signals
 One circuit can be studied as it changes in time or as it responds to each frequency.

 Numerical integration in time
 Time is cut into small steps. The app compares one full step with two half steps to judge the
 error.

  trapezoidal: x(n+1) = x(n) + h (f(n) + f(n+1)) / 2

 In code: kubara/circuit/transient.py, line 386: _error_estimate
  def _error_estimate(prepared: PreparedCircuit, x_full: list, x_half: list, x_prev: list,
                      node_count: int, abstol_v: float, abstol_i: float, reltol: float
                      ) -> tuple[float, str]:
      state = _state_indexes(prepared)
      names = prepared.circuit.node_names
      extras = [name for name, _ in prepared.system.extra_rows]
      worst, label = 0.0, ""
      for index in state:
          delta = abs(x_full[index] - x_half[index]) / 3.0  # Richardson gain for order 2
          if index < node_count:
              abstol, kind = abstol_v, f"V({names[index]})"
          else:
              abstol, kind = abstol_i, f"branch {extras[index - node_count]}"
          scale = abstol + reltol * max(abs(x_full[index]), abs(x_half[index]), abs(x_prev[i …
          value = delta / scale if scale > 0 else 0.0
          if value > worst:
      # … function continues

 One place it is called: kubara/circuit/transient.py, line 255
  error, worst = (math.inf, "half-step failed") if not ok_b else _error_estimate(

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 AC small-signal analysis
 Linearise about the DC point, then solve with complex numbers at each frequency.

  Zc = 1 / (j w C) ; ZL = j w L

 In code: kubara/circuit/ac.py, line 109: ac_sweep
  def ac_sweep(prepared: PreparedCircuit, bias: list, *, frequencies: list[float],
                probes: list[str] | None = None) -> ACResult:
      if bias is None:
          raise KubaraError("AC analysis requires a converged DC operating point")
      node_names = prepared.circuit.node_names
      targets = probes or [f"V({name})" for name in node_names]
      result = ACResult(frequencies=list(frequencies),
                         magnitudes={name: [] for name in targets},
                         phases={name: [] for name in targets},
                         decibels={name: [] for name in targets})
      for frequency in frequencies:
          omega = 2.0 * math.pi * frequency
          matrix, rhs = prepared.assemble_ac(bias, omega)
          try:
               x, info = prepared.solve(matrix, rhs)
          except Exception as exc:  # a singular small-signal matrix is data
      # … function continues

 One place it is called: kubara/engine.py, line 274
  sweep_result = ac_sweep(prepared, steady.x, frequencies=[float(f) for f in freqs],

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).
 Africa link: This is how you shape audio for a radio or public-address system.

The Science Inside Kubara Circuits  16

## The Science Inside Kubara Circuits (Donatien), page 17: Fast Fourier transform
 Fast Fourier transform
 Splits a sampled signal into its frequencies, much faster than the direct method.

  X[k] = sum x[n] e^(-j 2 pi k n / N)

 In code: kubara/math/fft.py, line 53: fft
  def fft(samples, *, inverse: bool = False) -> list[complex]:
      n = len(samples)
      if n == 0:
          return []
      if not is_power_of_two(n):
          raise KubaraError(f"fft needs a power-of-two length, got {n}. Use next_power_of_tw …
      data: list[complex] = [complex(v) for v in samples]
      _bit_reverse_permute(data)
      size = 2
      while size <= n:
          step = cmath.exp(-2j * math.pi / size)
          for start in range(0, n, size):
               factor = 1 + 0j
               for offset in range(size // 2):
                   even = data[start + offset]
                   odd = data[start + offset + size // 2]
      # … function continues

 One place it is called: kubara/math/fft.py, line 135
  spec = [abs(v) for v in fft(samples)]

 On screen: no dedicated button for this function was identified.
 Africa link: Useful for studying instruments such as the inanga. This is an idea, not an app feature.

 Total harmonic distortion
 Compares unwanted harmonics with the main tone. Lower is cleaner.

  THD = sqrt(V2^2 + V3^2 + ...) / V1

 In code: kubara/math/fft.py, line 126: thd
  def thd(samples, fundamental_bins: int = 1, *, window: str = "rect") -> float:
      n = len(samples)
      spec = [abs(v) for v in fft(samples)]
      if window != "rect":
          raise KubaraError("only the rectangular window is implemented so far")
      if fundamental_bins < 1 or fundamental_bins >= n // 2:
          raise KubaraError("fundamental bin out of range")
      fundamental = spec[fundamental_bins]
      if fundamental <= 0:
          raise KubaraError("THD: no fundamental found in the selected bin")
      harmonics = [spec[k * fundamental_bins] for k in range(2, (n // 2) // fundamental_bins …
      return math.sqrt(sum(h * h for h in harmonics)) / fundamental

 One place it is called: no direct call found in the engine, backend or scripts.
 On screen: no dedicated button for this function was identified.

The Science Inside Kubara Circuits  17

## The Science Inside Kubara Circuits (Donatien), page 18: Root finding (Brent)
 Root finding (Brent)
 Finds where a function equals zero while keeping the answer trapped between two limits.

  f(x) = 0, with f(lo) f(hi) < 0

 In code: kubara/math/scalars.py, line 36: brent
  def brent(f, lo: float, hi: float, *, tol: float = 1e-12, max_iter: int = 120) -> float:
      flo, fhi = f(lo), f(hi)
      if flo == 0:
          return lo
      if fhi == 0:
          return hi
      if flo * fhi > 0:
          raise KubaraError(f"brent: [{lo}, {hi}] does not bracket a root ({flo:.3g}, {fhi:. …
      if abs(flo) < abs(fhi):
          lo, hi, flo, fhi = hi, lo, fhi, flo
      c, fc = lo, flo
      d = e = hi
      mflag = True
      for _ in range(max_iter):
          if abs(fhi) < tol or abs(hi - lo) < tol * max(1.0, abs(hi)):
              return hi
      # … function continues

 One place it is called: kubara/verify/harness.py, line 215 (in a verification test)
  root = brent(lambda x: math.exp(x) + x - 2.0, -2.0, 2.0, tol=1e-14)

 On screen: no dedicated button for this function was identified.

 Simpson's rule
 Finds area under a curve using short parabolas.

  integral = h/3 (f0 + 4 f1 + 2 f2 + ... + fn)

 In code: kubara/math/scalars.py, line 123: integrate
  def integrate(f, lo: float, hi: float, *, n: int = 1000, method: str = "simpson") -> float:
      if n % 2 and method == "simpson":
          n += 1
      h = (hi - lo) / n
      if method == "trapezoid":
          acc = 0.5 * (f(lo) + f(hi))
          acc += sum(f(lo + i * h) for i in range(1, n))
          return acc * h
      acc = f(lo) + f(hi)
      for i in range(1, n):
          acc += f(lo + i * h) * (4 if i % 2 else 2)
      return acc * h / 3

 One place it is called: kubara/verify/harness.py, line 225 (in a verification test)
  quad = integrate(math.sin, 0.0, math.pi, n=2000, method="simpson")

 On screen: no dedicated button for this function was identified.

The Science Inside Kubara Circuits  18

## The Science Inside Kubara Circuits (Donatien), page 19: Least squares regression
 Least squares regression
 Draws the straight line that best fits measured points.

  minimise sum (y - a x - b)^2

 In code: kubara/math/scalars.py, line 250: linear_regression
  def linear_regression(xs, ys) -> tuple[float, float, float]:
      xs, ys = list(xs), list(ys)
      n = len(xs)
      if n < 2 or n != len(ys):
          raise KubaraError("linear_regression needs >= 2 matching points")
      mx, my = mean(xs), mean(ys)
      sxx = sum((x - mx) ** 2 for x in xs)
      sxy = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
      if sxx == 0:
          raise KubaraError("linear_regression: zero variance in x")
      slope = sxy / sxx
      intercept = my - slope * mx
      ss_tot = sum((y - my) ** 2 for y in ys)
      ss_res = sum((y - (slope * x + intercept)) ** 2 for x, y in zip(xs, ys))
      r2 = 1 - ss_res / ss_tot if ss_tot else 1.0
      return slope, intercept, r2

 One place it is called: no direct call found in the engine, backend or scripts.
 On screen: no dedicated button for this function was identified.
 Africa link: Fit your own field measurements and report R squared.

The Science Inside Kubara Circuits  19

## The Science Inside Kubara Circuits (Donatien), page 20: 6. Heat, noise and mechanics
 6. Heat, noise and mechanics
 A working circuit is also a physical object: it warms, it hisses and it bends.

 Thermal resistance and capacitance
 Heat flows like current, and temperature acts like voltage.

  C dT/dt = P - (T - Ta) / Rth

 In code: kubara/physics/thermal.py, line 114: ThermalPath.step
      def step(self, power_w: float, h: float) -> tuple[float, float]:
          if h <= 0.0:
              return self.temperature_k, 0.0
          if self.cth_j_per_k <= 0.0:
              # No heat capacity: the path is a pure algebraic resistor, instantaneous.
              new = self.steady_state(power_w)
              return new, self.rth_k_per_w
          k = h / (2.0 * self.cth_j_per_k * self.rth_k_per_w) if self.rth_k_per_w else 0.0
          src = (h / (2.0 * self.cth_j_per_k)) * (power_w + self.p_prev)
          # Tn(1+k) = Tp(1-k) + 2*k*Tamb + src  -- the ambient term comes from conduction a …
          # ends of the trapezoid, and forgetting it makes the steady state P*Rth above 0 K …
          # than above ambient (caught by THR-K-01, which measures the whole heating curve).
          new = (self.t_prev * (1.0 - k) + 2.0 * k * self.ambient_k + src) / (1.0 + k) if k \
              else self.t_prev + src
          gain = (h / (2.0 * self.cth_j_per_k)) / (1.0 + k)
          self.loss = 0.5 * ((self.t_prev - self.ambient_k) / self.rth_k_per_w
      # … function continues

 One place it is called: kubara/circuit/sim.py, line 407
  new_t, _gain = path.step(power.get(name, 0.0), h)

 On screen: Engine Lab → “Run analysis” (Figure 1, mark 1).

 Heat conduction on a grid
 A plate is divided into cells and heat balance is solved for every cell.

  steady state: net heat into each free cell = 0

 In code: kubara/heat.py, line 58: steady
  def steady(grid: Grid) -> dict:
      links = grid.link_g()
      n = grid.n
      free = [i for i in range(n) if i not in grid.fixed]
      pos = {cell: j for j, cell in enumerate(free)}
      m = len(free)
      A = [[0.0] * (m + 1) for _ in range(m)]
      for a, b, g in links:
          fa = pos.get(a)
          fb = pos.get(b)
          if fa is not None:
              A[fa][fa] += g
          if fb is not None:
              A[fb][fb] += g
          if fa is not None and fb is not None:
              A[fa][fb] -= g
      # … function continues

 One place it is called: backend/physics_api.py, line 64
  r = steady(g)

 On screen: Physics Lab → “Solve + heat map” (Figure 2, mark 1).
 Africa link: Good cooling matters in enclosed boxes under tropical sun.

The Science Inside Kubara Circuits  20

## The Science Inside Kubara Circuits (Donatien), page 21: Electronic noise
 Electronic noise
 Resistors and junctions make random voltage. Independent noise powers add.

  thermal: v^2 = 4 k T R B ; shot: i^2 = 2 q I B

 In code: kubara/noise.py, line 33: noise_analysis
  def noise_analysis(netlist_text: str, *, probes, start=1.0, stop=1e6, points=200,
                     temperature_k: float = 300.0) -> dict:
      from .circuit.dc import DCSolver
      from .circuit.sim import prepare
      from .engine import fixed_temperature
      from .netlist.parser import parse_netlist
      if points < 8 or not (0 < start < stop):
          raise ValueError("noise band needs points>=8 and 0<start<stop")
      circuit = parse_netlist(netlist_text).circuit
      prepared = prepare(circuit)
      fixed_temperature(prepared)
      bias = DCSolver(prepared).solve()
      if not bias.converged:
          raise ValueError("noise analysis refused: the DC bias did not converge")
      rows = {row["name"]: row for row in bias.elements}  # bias currents per element
      noisy = []
      # … function continues

 One place it is called: backend/physics_api.py, line 40
  return _guard(lambda: noise_analysis(request.netlist, probes=request.probes,

 On screen: Physics Lab → “Integrate noise” (Figure 2, mark 2).
 Africa link: Low noise helps weak rural radio and sensor signals.

 Cantilever beam bending
 A bar held at one end bends more as load and length rise.

  deflection = P L^3 / (3 E I)

 In code: kubara/mech.py, line 40: cantilever_tip
  def cantilever_tip(load_n: float, length_m: float, b_m: float, h_m: float,
                     material: str) -> dict:
      e, _rho, _cte = _mat(material)
      i = rect_i(b_m, h_m)
      if length_m <= 0:
          raise ValueError("length must be positive")
      delta = load_n * length_m ** 3 / (3.0 * e * i)
      stress = abs(load_n) * length_m * (h_m / 2.0) / i
      return {"formula": "tip = F L^3 / 3EI ; stress = F L c / I",
              "deflection_m": delta, "max_bending_pa": stress, "section_i_m4": i}

 One place it is called: backend/physics_api.py, line 88
  "cantilever": lambda: cantilever_tip(request.load_n, request.length_m,

 On screen: Physics Lab → “Compute” (Figure 2, mark 3).
 Africa link: Check a pole-mounted antenna bracket, then confirm with a qualified engineer.

The Science Inside Kubara Circuits  21

## The Science Inside Kubara Circuits (Donatien), page 22: Euler buckling
 Euler buckling
 A thin column in compression can suddenly bow sideways.

  Pcr = k pi^2 E I / L^2

 In code: kubara/mech.py, line 73: euler_buckling
  def euler_buckling(load_n: float, length_m: float, b_m: float, h_m: float,
                     material: str, end_condition: str = "pinned") -> dict:
      e, _rho, _ = _mat(material)
      i = rect_i(b_m, h_m)
      k_table = {"pinned": 1.0, "fixed": 4.0, "fixed-free": 0.25, "one-end-free": 0.25,
                 "cantilever": 0.25}  # effective-length factors (publis …
      if end_condition not in k_table:
          raise ValueError(f"unknown end condition '{end_condition}'; have {sorted(k_table)}")
      k = k_table[end_condition]
      p_cr = k * math.pi ** 2 * e * i / length_m ** 2
      return {"formula": "P_cr = k pi^2 E I / L^2 (k: pinned=1, fixed=4, fixed-free=0.25)",
              "critical_n": p_cr, "applied_n": load_n, "margin": p_cr / load_n if load_n els …

 One place it is called: backend/physics_api.py, line 93
  "buckling": lambda: euler_buckling(request.load_n, request.length_m,

 On screen: Physics Lab → “Compute” (Figure 2, mark 3).

 Thermal stress
 A clamped part that cannot expand builds up stress when heated.

  stress = E x alpha x dT

 In code: kubara/mech.py, line 88: thermal_stress
  def thermal_stress(delta_t_k: float, material: str, clamped: bool = True) -> dict:
      e, _rho, cte = _mat(material)
      stress = e * cte * delta_t_k if clamped else 0.0
      return {"formula": "sigma = E alpha dT (fully constrained) ; strain = alpha dT",
              "stress_pa": stress, "strain": cte * delta_t_k, "free_expansion_m_per_m":
              cte * delta_t_k}

 One place it is called: backend/physics_api.py, line 95
  "thermal": lambda: thermal_stress(request.delta_t_k, request.material),

 On screen: Physics Lab → “Compute” (Figure 2, mark 3).

The Science Inside Kubara Circuits  22

## The Science Inside Kubara Circuits (Donatien), page 23: 7. Transmission lines, antennas and
 7. Transmission lines, antennas and
 electromagnetics
 At high frequency a wire is no longer just a wire.

 Standing wave ratio
 Measures how much of a wave bounces back from a badly matched load.

  VSWR = (1 + |G|) / (1 - |G|)

 In code: kubara/rf/network.py, line 159: gamma_to_vswr
  def gamma_to_vswr(g: complex) -> float:
      magnitude = abs(g)
      if magnitude >= 1.0:
          return float("inf")
      return (1.0 + magnitude) / (1.0 - magnitude)

 One place it is called: kubara/verify/references_rf.py, line 157 (in a verification test)
  Check("VSWR from that gamma", 2.0, gamma_to_vswr(g), 1e-12, theory="(1+|g|)/(1-|g|)"),

 On screen: no dedicated button for this function was identified.

 Microstrip effective permittivity
 A board trace has field partly in board material and partly in air.

  e_eff lies between 1 and e_r

 In code: kubara/rf/network.py, line 69: microstrip_effective_epsilon
  def microstrip_effective_epsilon(width: float, height: float, epsilon_r: float) -> float:
      if width <= 0 or height <= 0:
          raise KubaraError("microstrip dimensions must be positive")
      if epsilon_r <= 0:
          raise KubaraError("relative permittivity must be positive")
      ratio = width / height
      return (epsilon_r + 1.0) / 2.0 + (epsilon_r - 1.0) / 2.0 * (1.0 + 12.0 / ratio) ** -0.5

 One place it is called: kubara/rf/network.py, line 102
  eps_eff = microstrip_effective_epsilon(width, height, epsilon_r)

 On screen: no dedicated button for this function was identified.

 L matching network
 Two reactive parts make a load look like the source so power transfers well.

  Zin = Z0 at the design frequency

The Science Inside Kubara Circuits  23

## The Science Inside Kubara Circuits (Donatien), page 24: In code: kubara/rf/network.py, line 243: l_match
 In code: kubara/rf/network.py, line 243: l_match
  def l_match(z_load: complex, z0: float, frequency: float) -> dict:
      omega = 2.0 * math.pi * frequency
      r, x = float(z_load.real), float(z_load.imag)
      if omega <= 0:
          raise KubaraError("frequency must be positive")
      if r <= 0:
          raise KubaraError("an L-match needs a positive resistance; add the loss that is re …
      alternatives: list[dict] = []
      if r < z0:
          magnitude = math.sqrt(max(r * (z0 - r), 0.0))
          for xt in ({magnitude, -magnitude} if magnitude else {0.0}):
              xs = xt - x
              b = xt / (r * z0)
              alternatives.append({"order": "series-then-shunt", "series_reactance": xs,
                                    "shunt_susceptance": b, "q": abs(xt) / r})
      elif r > z0:
      # … function continues

 One place it is called: kubara/verify/references_rf.py, line 167 (in a verification test)
  network = l_match(z_load, 50.0, 1e9)

 On screen: no dedicated button for this function was identified.
 Africa link: Matching gets more range from a small community transmitter.

 Butterworth filter
 A low-pass filter with a very flat passband.

  gk = 2 sin((2k - 1) pi / 2n)

 In code: kubara/rf/network.py, line 387: butterworth_lowpass
  def butterworth_lowpass(cutoff_hz: float, order: int, source_ohm: float = 50.0,
                          load_ohm: float = 50.0) -> dict:
      if order < 1:
          raise KubaraError("filter order must be >= 1")
      omega = 2.0 * math.pi * cutoff_hz
      gs = [2.0 * math.sin((2 * k - 1) * math.pi / (2.0 * order)) for k in range(1, order +  …
      gs.append(1.0)
      elements = []
      for index, g in enumerate(gs[:-1]):
          kind = "L" if index % 2 == 0 else "C"
          value = (source_ohm * g / omega) if kind == "L" else (g / (omega * source_ohm))
          elements.append({"position": index, "type": kind, "value": value})
      return {"type": "butterworth", "order": order, "cutoff_hz": cutoff_hz,
              "elements": elements, "termination": gs[-1], "ripple_db": 0.0}

 One place it is called: kubara/verify/references_rf.py, line 200 (in a verification test)
  prototype = butterworth_lowpass(1e6, 3, 50.0, 50.0)

 On screen: no dedicated button for this function was identified.

 Bounce diagram
 A step travels down a line and reflects back and forth until it settles.

  G = (ZL - Z0) / (ZL + Z0)

The Science Inside Kubara Circuits  24

## The Science Inside Kubara Circuits (Donatien), page 25: In code: kubara/rf/bounce.py, line 60: step_response
 In code: kubara/rf/bounce.py, line 60: step_response
  def step_response(step_v: float, source_z: float, line_z0: float, load_z: float,
                    t_delay: float, *, t_end: float, samples: int = 600) -> dict:
      if samples < 8 or t_end <= 0:
          raise ValueError("samples >= 8 and t_end > 0")
      info = bounce_events(step_v, source_z, line_z0, load_z, t_delay)
      events = info["events"]
      times = [t_end * i / (samples - 1) for i in range(samples)]
      v_load = [0.0] * samples
      v_src = [0.0] * samples
      for i, x in enumerate(times):
          acc_l = sum(dv for (te, node, dv) in events if node == "load" and x >= te - 1e-15)
          acc_s = sum(dv for (te, node, dv) in events if node == "source" and x >= te - 1e-15)
          if x > 0:
              acc_s += info["launched_v"]
          v_load[i], v_src[i] = acc_l, acc_s
      final_load = sum(dv for (te, node, dv) in events if node == "load")
      # … function continues

 One place it is called: backend/em_api.py, line 107
  r = step_response(b.vs, b.source_z, b.line_z0, load, b.t_delay_s,

 On screen: EM Lab → “Run bounces” (Figure 4, mark 1).

 Touchstone file format
 A standard text file for network (S) parameters that other RF tools can read.

  S11 = reflected wave / incoming wave

 In code: kubara/rf/touchstone.py, line 12: write_s1p
  def write_s1p(frequency_hz, s11, *, reference_impedance: float = 50.0,
                unit: str = "GHZ") -> str:
      freqs = list(frequency_hz)
      vals = list(s11)
      if len(freqs) != len(vals) or not freqs:
          raise ValueError("frequency and S lists must match and be non-empty")
      scale = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9}[unit.upper()]
      lines = [f"! Kubara v0.14 S1P R={reference_impedance}",
               f"#{unit.upper()} S RI R {reference_impedance:g}"]
      for f, s in zip(freqs, vals):
          lines.append(f"{f / scale:.9g} {s.real:.9g} {s.imag:.9g}")
      return "\n".join(lines) + "\n"

 One place it is called: backend/em_api.py, line 83
  doc = write_s1p(freqs, vals)

 On screen: EM Lab → “Sweep S1P + Touchstone” (Figure 4, mark 2).

 Coupled lines (even and odd modes)
 Two nearby lines are studied as same-polarity and opposite-polarity cases. Near and far
 crosstalk direction is still open work in this app.

  Ze = sqrt((L + Lm) / (C - Cm))

The Science Inside Kubara Circuits  25

## The Science Inside Kubara Circuits (Donatien), page 26: In code: kubara/rf/xtalk.py, line 27: coupled_line_modes
 In code: kubara/rf/xtalk.py, line 27: coupled_line_modes
  def coupled_line_modes(*, l0: float, l_m: float, c0: float, c_m: float,
                         length: float) -> dict:
      if min(l0, c0, length) <= 0 or abs(l_m) >= l0 or abs(c_m) >= c0:
          raise ValueError("positive l0,c0,length and |coupling| < self terms")
      ze = math.sqrt((l0 + l_m) / (c0 + c_m))
      zo = math.sqrt((l0 - l_m) / (c0 - c_m))
      vpe = 1.0 / math.sqrt((l0 + l_m) * (c0 + c_m))
      vpo = 1.0 / math.sqrt((l0 - l_m) * (c0 - c_m))
      k_l = l_m / l0
      k_c = c_m / c0
      zself = math.sqrt(l0 / c0)
      tem = abs(ze - zo) < 1e-12
      velocity_matched = abs(length / vpe - length / vpo) < 1e-15 * max(1.0, length)
      return {"ze": ze, "zo": zo, "v_even": vpe, "v_odd": vpo,
              "td_even_s": length / vpe, "td_odd_s": length / vpo,
              "k_l": k_l, "k_c": k_c, "k_sum": k_l + k_c,
      # … function continues

 One place it is called: backend/em_api.py, line 126
  return _guard(lambda: coupled_line_modes(l0=b.l0, l_m=b.l_m, c0=b.c0, c_m=b.c_m,

 On screen: EM Lab → “Even/Odd modal view” (Figure 4, mark 3).

 Friis free-space path loss
 Signal spreads out with distance, so it weakens.

  loss (dB) = 20 log10(4 pi d / lambda)

 In code: kubara/rf/antenna.py, line 35: fspl_db
  def fspl_db(distance_m: float, f_hz: float) -> float:
      if distance_m <= 0 or f_hz <= 0:
          raise ValueError("distance and frequency positive")
      lam = wavelength(f_hz)
      return 20.0 * math.log10(4.0 * math.pi * distance_m / lam)

 One place it is called: kubara/rf/antenna.py, line 94
  path = fspl_db(distance_m, f_hz)

 On screen: EM Lab → “Pattern + FSPL” (Figure 4, mark 4).
 Africa link: Plan links between hills, then add real terrain losses.

 Loop inductance
 A wire loop stores magnetic energy, more when it is larger.

  L = u0 R (ln(8R/a) - 7/4)

 In code: kubara/rf/magnetic.py, line 62: loop_inductance
  def loop_inductance(radius: float, wire_radius: float, mu_r: float = 1.0) -> dict:
      if wire_radius <= 0 or radius <= 0:
          raise ValueError("radii must be positive")
      if wire_radius / radius > 0.1:
          raise ValueError(f"formula valid for a/R <= 0.1, got {wire_radius / radius:.3f} "
                           "(thin-loop assumption refused, not stretched)")
      mu = MU0 * mu_r
      l = mu * radius * (math.log(8.0 * radius / wire_radius) - 1.75)
      return {"formula": "L = mu0 R (ln(8R/a) - 7/4)", "henries": l,
              "validity": "a/R <= 0.1, round wire, low frequency"}

 One place it is called: backend/em_api.py, line 41
  return _guard(lambda: {**loop_inductance(b.radius_m, b.wire_radius_m),

 On screen: EM Lab → “Loop L (Rosa)” (Figure 4, mark 5).

The Science Inside Kubara Circuits  26

## The Science Inside Kubara Circuits (Donatien), page 27: Biot-Savart law
 Biot-Savart law
 Gives the magnetic field made by a short piece of current-carrying wire.

  dB = (u0 / 4 pi) I dl x r / |r|^3

 In code: kubara/rf/magnetic.py, line 24: biot_savart_segment
  def biot_savart_segment(current: float, a: tuple, b: tuple, p: tuple,
                          mu: float = MU0) -> tuple:
      ab = [b[i] - a[i] for i in range(3)]
      ap = [p[i] - a[i] for i in range(3)]
      len2 = sum(c * c for c in ab)
      if len2 == 0.0:
          raise ValueError("zero-length filament")
      t = (ap[0] * ab[0] + ap[1] * ab[1] + ap[2] * ab[2]) / len2  # projection parameter
      foot = [a[i] + t * ab[i] for i in range(3)]
      dvec = [p[i] - foot[i] for i in range(3)]
      d = math.sqrt(sum(c * c for c in dvec))
      if d == 0.0:
          raise ValueError("field point lies on the filament: B is singular there")
      l1 = t * math.sqrt(len2)  # signed distance foot→a
      l2 = (1.0 - t) * math.sqrt(len2)  # signed distance foot→b
      s1 = l1 / math.hypot(l1, d) if l1 else 0.0
      # … function continues

 One place it is called: kubara/rf/magnetic.py, line 163
  bz = biot_savart_segment(current, a, b, (px, py, 0.0), mu)

 On screen: no dedicated button for this function was identified.

 Skin depth
 High-frequency current crowds near the surface of a conductor.

  d = sqrt(2 / (w u sigma))

 In code: kubara/rf/emc.py, line 30: skin_depth
  def skin_depth(f_hz: float, sigma_s_m: float, mu_r: float = 1.0) -> dict:
      if f_hz <= 0 or sigma_s_m <= 0:
          raise ValueError("positive frequency and conductivity")
      mu = 1.25663706127e-6 * mu_r
      d = math.sqrt(2.0 / (2.0 * math.pi * f_hz * mu * sigma_s_m))
      return {"formula": "delta = sqrt(2/(w mu sigma))", "metres": d}

 One place it is called: no direct call found in the engine, backend or scripts.
 On screen: no dedicated button for this function was identified.

 Laplace equation (field solver)
 Voltage in empty space settles to the average of its neighbours.

  div(e grad V) = 0

The Science Inside Kubara Circuits  27

## The Science Inside Kubara Circuits (Donatien), page 28: In code: kubara/rf/field.py, line 134: solve_potential
 In code: kubara/rf/field.py, line 134: solve_potential
  def solve_potential(mesh: Mesh2D, *, iterations: int = 20000, tolerance: float = 1e-9,
                      omega: float | None = None, v_left: float = 0.0, v_right: float = 0.0,
                      v_top: float = 0.0, v_bottom: float = 0.0) -> dict:
      """Relax ``div(eps grad V) = 0`` to convergence on a 5-point finite-difference mesh.
      Nodes covered by a conductor region are pinned (Dirichlet). Nodes on the outer frame
      take the frame voltages given as arguments so a plate can reach the edge of the domain …
      if the frame were force-grounded it would short a plate that touches it and the extrac …
      capacitance would be meaningless.
      Returns the potential array plus measured convergence data: sweep count, the worst
      per-sweep update, and the discrete divergence residual
          max over free nodes of |sum_k eps_k (V_k - V_0)| / (sum_k eps_k * Vmax)
      which is the quantity that must vanish for the difference equation to be satisfied.
      A solver that reports "done" without a residual is not a solver, it is a random number
      generator with extra steps.
      """
      nx, ny = mesh.nx, mesh.ny
      # … function continues

 One place it is called: kubara/rf/field.py, line 257
  result = solution or solve_potential(mesh, voltage=voltage)

 On screen: no dedicated button for this function was identified.

 Rise-time budget
 Slow stages add up. The total edge is slower than each part.

  t_total = sqrt(t1^2 + t2^2 + ...)

 In code: kubara/rf/si.py, line 15: rise_time_budget
  def rise_time_budget(parts_s: list) -> dict:
      if not parts_s or any(p <= 0 for p in parts_s):
          raise ValueError("rise-time parts must be positive")
      acc = sum(1.0 / p ** 2 for p in parts_s)
      return {"formula": "1/Tr^2 = sum 1/Ti^2", "tr_s": 1.0 / math.sqrt(acc)}

 One place it is called: scripts/run_em.py, line 135 (command-line script)
  out = rise_time_budget([float(p) for p in args.parts.split(",")])

 On screen: no dedicated button for this function was identified.

The Science Inside Kubara Circuits  28

## The Science Inside Kubara Circuits (Donatien), page 29: 8. Digital logic and hardware languages
 8. Digital logic and hardware languages
 Here signals are states, not smooth voltages.

 Boolean logic gates
 AND, OR, NOT and others combine true and false inputs. The Logic Lab page does its own
 version in JavaScript.

  Y = A.B ; Y = A + B

 In code: kubara/digital/gates.py, line 46: evaluate
  def evaluate(name: str, inputs, select=None) -> Logic:
      name = name.upper()
      values = list(inputs)
      if name == "AND":
          return _and(values)
      if name == "NAND":
          return _negate(_and(values))
      if name == "OR":
          return _or(values)
      if name == "NOR":
          return _negate(_or(values))
      if name in ("XOR", "XNOR"):
          if X in values or Z in values:
              return X
          parity = ONE if sum(1 for v in values if v is ONE) % 2 else ZERO
          return parity if name == "XOR" else _negate(parity)
      # … function continues

 One place it is called: kubara/digital/gates.py, line 122
  rows.append((bits, sel, evaluate(name, bits, sel)))

 On screen: no dedicated button for this function was identified.

 Quine-McCluskey minimisation
 Removes unnecessary terms so a circuit needs fewer gates.

  A.B + A.B' = A

 In code: kubara/digital/api.py, line 111: boolean_simplify
  def boolean_simplify(minterms, inputs: int, *, dontcares=None) -> list[tuple[int, int]]:
      minterms = sorted({int(m) for m in minterms})
      dontcares = sorted({int(d) for d in (dontcares or [])})
      full = (1 << inputs) - 1
      if not minterms:
          return []
      if len(minterms) == (1 << inputs):
          return [(0, 0)]  # always 1: no literals survive
      working = {(m, full) for m in minterms + dontcares}
      primes: set[tuple[int, int]] = set()
      while working:
          levels: dict[int, set[tuple[int, int]]] = {}
          for value, mask in working:
              levels.setdefault(bin(mask & full).count("1") * 0 + mask.bit_count(), set()).a …
          merged: set[tuple[int, int]] = set()
          consumed: set[tuple[int, int]] = set()
      # … function continues

 One place it is called: kubara/digital/api.py, line 277
  equations[f"ns{bit}"] = expression(boolean_simplify(ones, len(inputs) + width),

 On screen: no dedicated button for this function was identified.
 Africa link: Fewer gates mean less cost and power.

The Science Inside Kubara Circuits  29

## The Science Inside Kubara Circuits (Donatien), page 30: Four-state logic
 Four-state logic
 A wire can be 0, 1, unknown (X) or disconnected (Z).

  two different strong drivers give X

 In code: kubara/digital/signal.py, line 76: resolve_wire
  def resolve_wire(values) -> Logic:
      driven = [v for v in values if v is not Logic.Z]
      if not driven:
          return Logic.Z
      distinct = set(driven)
      if len(distinct) == 1:
          return next(iter(distinct))
      if Logic.X in distinct:
          return Logic.X
      return Logic.X

 One place it is called: kubara/verify/references_digital.py, line 87 (in a verification test)
  ("two drivers fighting is X, not a silent 0", resolve_wire([ONE, ZERO]), X),

 On screen: no dedicated button for this function was identified.

 Lexical analysis of Verilog
 Source text is cut into words before it can be understood.

  text -> tokens -> tree -> simulation

 In code: kubara/hdl/lexer.py, line 62: tokenize
  def tokenize(text: str, filename: str = "source") -> list[Tok]:
      tokens: list[Tok] = []
      i, line, n = 0, 1, len(text)
      while i < n:
          ch = text[i]
          if ch == "\n":
              line += 1
              i += 1
              continue
          if ch in " \t\r\f\v":
              i += 1
              continue
          if ch == "/" and text.startswith("//", i):
              end = text.find("\n", i)
              i = n if end == -1 else end
              continue
      # … function continues

 One place it is called: kubara/hdl/parser.py, line 38
  parser = _Parser(tokenize(text, filename), filename)

 On screen: HDL Lab → “Run simulation” (Figure 6, mark 1).

 Elaboration (IEEE 1364 style)
 Module definitions become a real tree of connected instances. Only a subset of Verilog is
 supported.

  top module -> child instances

 In code: kubara/hdl/elab.py, line 139: elaborate
  def elaborate(design: Design, top: str, *, until_ticks: int) -> Instance:
      if top not in design.defs:
          raise HDLError(f"no module '{top}'; defined: " + ", ".join(sorted(design.defs)))
      return _instantiate(design, design.defs[top], (top,), overrides=None, stack=())

The Science Inside Kubara Circuits  30

## The Science Inside Kubara Circuits (Donatien), page 31: One place it is called: backend/hdl_api.py, line 74
 One place it is called: backend/hdl_api.py, line 74
  inst = elaborate(design, top, until_ticks=request.until)  # errors honestly

 On screen: HDL Lab → “Run simulation” (Figure 6, mark 1).

 Value Change Dump (VCD)
 A standard file that records when each signal changes, for waveform viewers.

  #time then new value

 In code: kubara/hdl/vcd.py, line 31: to_vcd
  def to_vcd(sim) -> str:
      lines = [f"$timescale {sim.timescale_text} $end"]
      index = 0
      ids = {}
      scopes = {}
      def emit_signal(sig):
          nonlocal index
          code = _code(index)
          index += 1
          ids[sig.path] = code
          var = (".str" if sig.spec.kind == "mem" else "wire" if sig.spec.kind == "wire"
                  else "reg"), code, sig.spec.width, sig.spec.path.split(".")[-1]
          scopes.setdefault(".".join(sig.spec.path.split(".")[:-1]) or "top", []).append(var)
      for sig in sim.siglist:
          emit_signal(sig)
      for path, vars_ in scopes.items():
      # … function continues

 One place it is called: kubara/hdl/__init__.py, line 59
  result.vcd = to_vcd(sim)

 On screen: HDL Lab → “Download .vcd” (Figure 6, mark 2).

The Science Inside Kubara Circuits  31

## The Science Inside Kubara Circuits (Donatien), page 32: 9. Making a board: standards and
 9. Making a board: standards and
 algorithms
 A design is only useful if a factory can read it and the board can be built.

 Stripline impedance (IPC-2141)
 A published formula estimates the impedance of a trace buried between planes.

  Z depends on width, spacing, copper and e_r

 In code: kubara/pcb/stackup.py, line 39: stripline
  def stripline(width_mil: float, b_mil: float, er: float, copper_mil: float = 1.2) -> float:
      if min(width_mil, b_mil, er - 1) <= 0:
          raise ValueError("positive geometry and er>1 required")
      if width_mil / b_mil > 1.0 or copper_mil >= b_mil / 3.0:
          raise ValueError("valid for w/b<=1 and thin copper (refused otherwise)")
      return 60.0 / math.sqrt(er) * math.log(1.9 * b_mil / (0.8 * width_mil + copper_mil))

 One place it is called: kubara/pcb/stackup.py, line 57
  else (lambda w: stripline(w, p["b_mil"], p["er"], p["copper_mil"]))

 On screen: PCB Lab → “Solve trace width” (Figure 3, mark 1).

 A* path search
 Routes a trace by trying the most promising cells first.

  cost = distance so far + estimate to go

 In code: kubara/pcb/route.py, line 143: _astar
  def _astar(starts, target, obstacles, cols, rows, grid):
      gx, gy = target[0] // grid, target[1] // grid
      via_cost = 4
      heap, counter = [], 0
      for (sx, sy) in {(x // grid, y // grid) for x, y in starts}:
          for layer in (0, 1):
              heapq.heappush(heap, (abs(sx - gx) + abs(sy - gy), counter, sx, sy, layer, Non …
              counter += 1
      seen, came = set(), {}
      while heap:
          _f, _c, x, y, layer, prev = heapq.heappop(heap)
          if (x, y, layer) in seen:
              continue
          seen.add((x, y, layer))
          came[(x, y, layer)] = prev
          if (x, y) == (gx, gy):
      # … function continues

 One place it is called: kubara/pcb/route.py, line 49
  path = _astar(tree, target, obstacles, cols, rows, grid)

 On screen: PCB Lab → “Build + route + DRC” (Figure 3, mark 2).

The Science Inside Kubara Circuits  32

## The Science Inside Kubara Circuits (Donatien), page 33: Design rule check
 Design rule check
 Measures gaps and sizes against manufacturing limits.

  actual clearance >= minimum clearance

 In code: kubara/pcb/drc.py, line 30: run
  def run(board) -> dict:
      rules = board.rules
      findings = []
      pads = list(_pads(board))
      def add(rule, want, got, where, message, severity="error"):
          findings.append({"rule": rule, "want_mil": want, "got_mil": round(float(got), 2),
                           "where": [int(w) for w in where], "message": message,
                           "severity": severity})
      # 1. copper-to-copper (pad rects; same-part neighbours included, as fabs do)
      for i in range(len(pads)):
          for j in range(i + 1, len(pads)):
              r1 = _rect(pads[i][2], pads[i][3], pads[i][4])
              r2 = _rect(pads[j][2], pads[j][3], pads[j][4])
              gap = _edge_gap(r1, r2)
              if gap < rules.pad_to_pad:
                  add("pad-to-pad-clearance", rules.pad_to_pad, gap,
      # … function continues

 One place it is called: kubara/pcb/__init__.py, line 19
  report = drc.run(board)

 On screen: PCB Lab → “Build + route + DRC” (Figure 3, mark 2).
 Africa link: Catching a fault on screen avoids wasting an imported board.

 Gerber (RS-274X)
 The common image format for copper, mask and silkscreen layers.

  apertures + moves + flashes

 In code: kubara/pcb/gerber.py, line 39: render_layer
  def render_layer(board, purpose: str) -> str:
      ap = _Apertures()
      events: list[tuple] = []  # ("flash",name,x,y) | ("move",x,y) | ("draw",name, …
      side = "top" if purpose.endswith("top") else "bottom"
      for part in board.parts.values():
          pside = "bottom" if part.bottom else "top"
          if purpose.startswith(("copper", "mask", "silk")) and pside != side:
              continue
          for (x, y, pad, _i) in part.pads():
              if purpose.startswith("copper"):
                  name = ap.get("C", pad.w) if pad.shape == "round" \
                       else ap.get("R", pad.w, pad.h)
                  events.append(("flash", name, x, y))
              elif purpose.startswith("mask"):
                  grow = 8
                  name = ap.get("C", pad.w + grow) if pad.shape == "round" \
      # … function continues

 One place it is called: backend/pcb_api.py, line 70
  files = {name: gerber.render_layer(board, purpose)

 On screen: PCB Lab → “Get fab files” (Figure 3, mark 3).

The Science Inside Kubara Circuits  33

## The Science Inside Kubara Circuits (Donatien), page 34: Excellon drill file
 Excellon drill file
 Lists drill sizes and hole positions.

  tool list then X, Y coordinates

 In code: kubara/pcb/drill.py, line 12: render
  def render(board) -> str:
      tools: dict[int, str] = {}
      holes = []
      for part in board.parts.values():
          for (x, y, pad, _i) in part.pads():
              if not pad.drill:
                  continue
              if pad.drill not in tools:
                  tools[pad.drill] = f"T{len(tools) + 1:02d}"
              holes.append((pad.drill, x, y))
      lines = ["M48", "INCH,TZ", "; plated through holes — Kubara v0.12"]
      for dia, name in sorted(tools.items(), key=lambda kv: int(kv[1][1:])):
          lines.append(f"{name}C{dia / 1000.0:.4f}")
      lines.append("M71")
      lines.append("%")
      current = None
      # … function continues

 One place it is called: backend/pcb_api.py, line 72
  files["drill.drl"] = drill.render(board)

 On screen: PCB Lab → “Get fab files” (Figure 3, mark 3).

The Science Inside Kubara Circuits  34

## The Science Inside Kubara Circuits (Donatien), page 35: 10. Design quality: statistics and reliability
 10. Design quality: statistics and reliability
 Real parts are never exactly their printed value.

 Sensitivity analysis
 Shows which part changes the output most.

  S = d(ln Y) / d(ln P)

 In code: kubara/automation.py, line 162: sensitivity
  def sensitivity(netlist: str, parameters: list[Parameter], probes: list[str], *,
                  analysis: str = "dc", settings: dict | None = None,
                  step_pct: float = 1.0) -> dict:
      baseline = _solve(netlist, analysis, probes, settings or {})
      values = {probe: _measure(baseline, probe) for probe in probes}
      rows: list[dict] = []
      for parameter in parameters:
          nominal = parameter["nominal"]
          span = abs(nominal) * (step_pct / 100.0) or step_pct
          row = {"ref": parameter["ref"], "label": parameter["label"], "nominal": nominal,
                 "sensitivities": {}, "raw": {}}
          for probe in probes:
              up = _measure(_solve(with_value(netlist, parameter["ref"], nominal + span),
                                   analysis, probes, settings or {}), probe)
              down = _measure(_solve(with_value(netlist, parameter["ref"], nominal - span),
                                     analysis, probes, settings or {}), probe)
      # … function continues

 One place it is called: kubara/automation.py, line 256
  for row in sensitivity(netlist, parameters, probes, analysis=analysis,

 On screen: Automation Lab → “Run study” (Figure 7, mark 1).

 Worst-case analysis
 Tries tolerance limits to find the lowest and highest result.

  corners = 2^n for n toleranced parts

 In code: kubara/automation.py, line 244: worst_case
  def worst_case(netlist: str, parameters: list[Parameter], probes: list[str], *,
                 analysis: str = "dc", settings: dict | None = None,
                 spec: dict[str, tuple[float, float]] | None = None) -> dict:
      grid = corner_grid(netlist, parameters, probes, analysis=analysis, settings=settings)
      monotone, non_monotone = [], []
      for row in sensitivity(netlist, parameters, probes, analysis=analysis,
                             settings=settings)["rows"]:
          for probe, value in row["sensitivities"].items():
              (monotone if abs(value) != float("inf") else non_monotone).append(
                  {"ref": row["ref"], "probe": probe, "sensitivity": value})
      if non_monotone:
          for entry in non_monotone:
              parameter = next(p for p in parameters if p["ref"] == entry["ref"])
              samples = []
              for factor in (0.0, 0.25, 0.5, 0.75, 1.0):
                  value = parameter.low + factor * (parameter.high - parameter.low)
      # … function continues

 One place it is called: kubara/automation.py, line 788
  worst = worst_case(netlist, parameters, probes, analysis=analysis, settings=settings, spec …

 On screen: Automation Lab → “Run study” (Figure 7, mark 1).

The Science Inside Kubara Circuits  35

## The Science Inside Kubara Circuits (Donatien), page 36: Monte Carlo method
 Monte Carlo method
 Draws many random part values and counts how often the design passes.

  yield = passes / samples

 In code: kubara/automation.py, line 290: monte_carlo
  def monte_carlo(netlist: str, parameters: list[Parameter], probes: list[str], *,
                  samples: int = 200, seed: int = 20261230, distribution: str = "uniform",
                  analysis: str = "dc", settings: dict | None = None,
                  spec: dict[str, tuple[float, float]] | None = None) -> dict:
      rng = random.Random(seed)
      draws: list[dict] = []
      for _ in range(int(samples)):
          text = netlist
          chosen = {}
          for parameter in parameters:
              centre, half = parameter["nominal"], (parameter.high - parameter.low) / 2.0
              if distribution == "gaussian":
                  factor = max(-3.0, min(3.0, rng.gauss(0.0, 1.0))) / 3.0
              elif distribution == "trapezoid":
                  factor = (rng.triangular(-1.0, 1.0, 0.0))
              else:
      # … function continues

 One place it is called: kubara/automation.py, line 789
  monte = monte_carlo(netlist, parameters, probes, samples=samples, seed=seed, spec=spec,

 On screen: Automation Lab → “Run study” (Figure 7, mark 1).
 Africa link: Design for the parts you can really buy locally.

 Nelder-Mead optimisation
 Moves a small shape of trial points towards a better design without derivatives.

  reflect, expand, contract, shrink

 In code: kubara/automation.py, line 350: optimise
  def optimise(netlist: str, parameters: list[Parameter], objective, *,
               iterations: int = 120, tolerance: float = 1e-9, seed: int = 0) -> dict:
      if not parameters:
          raise KubaraError("optimise: no parameters to move")
      n = len(parameters)
      bounds = []
      for parameter in parameters:
          span = max(abs(parameter.high - parameter.low), abs(parameter["nominal"]) * 0.05)
          nominal = parameter["nominal"]
          low, high = nominal - 5 * span, nominal + 5 * span
          # A search must not cross zero: a positive part value stays positive (and vice ver …
          if nominal > 0:
              low = max(low, nominal * 0.01)
          elif nominal < 0:
              high = min(high, nominal * 0.01)
          bounds.append((low, high))
      # … function continues

 One place it is called: backend/automation_api.py, line 158
  return _guard(lambda: optimise(request.netlist, params, objective))

 On screen: Automation Lab → “Optimise” (Figure 7, mark 2).

The Science Inside Kubara Circuits  36

## The Science Inside Kubara Circuits (Donatien), page 37: Fault injection
 Fault injection
 Opens or shorts each part to see whether the output reveals the fault.

  change = |faulty - good| / good

 In code: kubara/automation.py, line 456: fault_scan
  def fault_scan(netlist: str, refs: list[str], probes: list[str], *, analysis: str = "dc",
                 settings: dict | None = None, threshold_pct: float = 5.0) -> dict:
      baseline = _solve(netlist, analysis, probes, settings or {})
      nominal = {probe: _measure(baseline, probe) for probe in probes}
      findings = []
      for ref in refs:
          kind = (ref[0] or "").upper()
          original = _element_value(netlist, ref)
          if original is None:
              raise KubaraError(f"fault_scan: '{ref}' is not a component in this netlist")
          for mode, factor in (("open", 1e9), ("short", 1e-9)):
              if kind == "V" and mode == "open":
                  value = 0.0  # an open ideal source is modelled as 0 V  …
              elif kind == "I" and mode == "short":
                  value = 0.0
              elif kind in ("L",) and mode == "open":
      # … function continues

 One place it is called: kubara/automation.py, line 797
  out["faults"] = fault_scan(netlist, fault_refs, probes, analysis=analysis, settings=settin …

 On screen: Automation Lab → “Fault scan” (Figure 7, mark 3).
 Africa link: This supports repair culture: know which fault you can detect.

 Preferred values (IEC 60063)
 Parts are sold in standard steps such as E24.

  choose the nearest series value

 In code: kubara/automation.py, line 544: select_value
  def select_value(target: float, series: str = "E24", count: int = 3) -> dict:
      if target <= 0:
          raise KubaraError(f"select_value: target must be positive (got {target})")
      if series not in SERIES:
          raise KubaraError(f"select_value: unknown series '{series}'; have {sorted(SERIES)}")
      decade = 10 ** math.floor(math.log10(target))
      mantissa = target / decade
      candidates = []
      for multiplier in (0.1, 1.0, 10.0):
          for base in SERIES[series]:
              value = base * decade * multiplier
              candidates.append((abs(value - target) / target, value))
      candidates.sort()
      picks = []
      for error, value in candidates:
          if not any(abs(value - p["value"]) < 1e-12 * max(value, 1.0) for p in picks):
      # … function continues

 One place it is called: backend/automation_api.py, line 263
  return select_value(_si(request.target), series=request.series, count=request.count)

 On screen: Automation Lab → “Nearest E24” (Figure 7, mark 4).

The Science Inside Kubara Circuits  37

## The Science Inside Kubara Circuits (Donatien), page 38: Part-count reliability
 Part-count reliability
 Adds failure rates of all parts for a rough lifetime estimate. It is educational, not a
 certification.

  MTBF = 10^9 / total FIT (hours)

 In code: kubara/automation.py, line 591: reliability_estimate
  def reliability_estimate(rows: list[dict], *, environment: str = "GB",
                           years: float = 10.0, quality: str = "commercial") -> dict:
      base = {"R": 0.003, "C": 0.0062, "L": 0.0071, "D": 0.0070, "Q": 0.0438, "M": 0.0438,
              "V": 0.021, "I": 0.021, "U": 0.0388, "E": 0.0388, "G": 0.0388, "S": 0.0012}
      env_multipliers = {"CLC": 6.0, "GB": 1.0, "INS": 4.0, "AR": 9.0, "MF": 4.0, "VC": 6.0}
      quality_multipliers = {"commercial": 1.0, "industrial": 0.6, "military": 0.2, "aerospa …
      if environment not in env_multipliers:
          raise KubaraError(f"reliability: unknown environment '{environment}'; "
                             f"have {sorted(env_multipliers)}")
      if quality not in quality_multipliers:
          raise KubaraError(f"reliability: unknown quality level '{quality}'")
      #: rates are failures per 1e6 hours (MIL-HDBK-217F part-count class rates); FIT is per …
      total_million, contributions = 0.0, []
      for row in rows:
          kind = (row.get("element") or row.get("ref") or "?")[0].upper()
          lambda_base = base.get(kind, 0.01)
      # … function continues

 One place it is called: kubara/automation.py, line 801
  out["reliability"] = reliability_estimate(stress["rows"])

 On screen: Automation Lab → “Reliability” (Figure 7, mark 5).
 Africa link: Long life means less electronic waste.

 Power stress and derating
 Checks that each part runs well below its rating.

  P actual <= derating x P rated

 In code: kubara/automation.py, line 508: stress_report
  def stress_report(netlist: str, refs: list[str] | None = None, *, analysis: str = "dc",
                    settings: dict | None = None, packages: dict | None = None) -> dict:
      from .core.project import load_document  # late import: reports are optional h …
      result = _solve(netlist, analysis, [], settings or {})
      # The solver already reports element voltage, current and power for every element it s …
      # stress is read from that record instead of being recomputed here: one source of trut …
      dissipation = {e.get("name"): e.get("p", 0.0) for e in result.data.get("elements", [])}
      table = dict(PACKAGES, **(packages or {}))
      rows = []
      elements = {e.get("name"): e for e in result.data.get("elements", [])}
      for name, watts in sorted(dissipation.items(), key=lambda kv: -abs(kv[1])):
          if refs and not any(name.upper().startswith(r.upper()) or name.upper() == r.upper()
                              for r in refs):
              continue
          element = elements.get(name, {})
          package = element.get("footprint") or ""
      # … function continues

 One place it is called: kubara/automation.py, line 799
  stress = stress_report(netlist, analysis=analysis, settings=settings)

 On screen: Automation Lab → “Stress” (Figure 7, mark 6).

The Science Inside Kubara Circuits  38

## The Science Inside Kubara Circuits (Donatien), page 39: Battery runtime (Peukert style)
 Battery runtime (Peukert style)
 A battery delivers less usable charge when drained fast.

  time falls roughly as 1 / I^k

 In code: kubara/product.py, line 48: battery_runtime
  def battery_runtime(capacity_mah: float, load_ma: float, *, depth: float = 0.8,
                      peukert: float = 1.05) -> dict:
      if capacity_mah <= 0 or load_ma <= 0:
          raise KubaraError("battery_runtime: capacity and load must both be positive")
      if not 0 < depth <= 1:
          raise KubaraError(f"battery_runtime: depth of discharge must be in (0, 1] (got {de …
      # Peukert's law in SI: t[h] = C[Ah] / I[A]^k, with C in ampere-hours and I in amperes.
      hours = (capacity_mah / 1000.0) / ((load_ma / 1000.0) ** peukert)
      usable = hours * depth
      return {"capacity_mah": capacity_mah, "load_ma": load_ma, "peukert": peukert,
              "depth": depth, "hours": usable, "minutes": usable * 60.0,
              "formula": "t = depth * (C / I^k) with C in Ah, I in A, k=1 for ideal"}

 One place it is called: kubara/verify/references_automation.py, line 201 (in a verification test)
  rt = battery_runtime(2000, 120, depth=0.8, peukert=1.0)

 On screen: no dedicated button for this function was identified.
 Africa link: Essential for off-grid lamps, radios and phones.

 Link budget
 Add the gains and subtract the losses to see whether a signal arrives.

  Pr = Pt + gains - losses (dB)

 In code: kubara/product.py, line 102: link_budget_db
  def link_budget_db(tx_dbm: float, gains: list[float], losses: list[float],
                     sensitivity_dbm: float) -> dict:
      rx = tx_dbm + sum(gains) - sum(losses)
      return {"rx_dbm": rx, "margin_db": rx - sensitivity_dbm, "usable": rx > sensitivity_dbm,
              "formula": "Prx = Ptx + sum(gains) - sum(losses)"}

 One place it is called: no direct call found in the engine, backend or scripts.
 On screen: no dedicated button for this function was identified.

The Science Inside Kubara Circuits  39

## The Science Inside Kubara Circuits (Donatien), page 40: 11. Computer science that holds it together
 11. Computer science that holds it together
 Electrical meaning depends on correct data structures.

 Graph theory: union-find nets
 Pins joined by wires, labels or touching positions are merged into one net. Accidental
 touching can also join them.

  same set = same electrical node

 In code: kubara/core/project.py, line 386: build_connectivity
  def build_connectivity(project: Project, cell: str | None = None,
                          ) -> tuple[DisjointSet, dict[str, str]]:
      dsu = DisjointSet()
      parts = [p for p in project.parts if cell is None or p.cell == cell]
      wires = [w for w in project.wires if cell is None or w.cell == cell]
      labels = [l for l in project.labels if cell is None or _label_cell(l) == cell]
      # register every pin so isolated parts still form (single-pin) nets
      for part in parts:
          try:
               symbol = project.symbol_of(part)
          except TopologyError:
               continue
          for pin in symbol.pins:
               dsu.find(f"{part.id}:{pin.name}")
      for wire in wires:
          dsu.union(wire.a, wire.b)
      # … function continues

 One place it is called: kubara/core/project.py, line 478
  return build_connectivity(project, cell)

 On screen: Project Lab → “Check + simulate” (Figure 8, mark 1).

 Electrical rule check
 Looks for design mistakes before simulation, such as bad references and risky connections.

  rules -> findings

 In code: kubara/project/erc.py, line 100: run_erc
  def run_erc(document: dict, compiled: dict | None = None, *,
               treat_warnings_as_errors: bool = False) -> dict:
      project = load_document(document)
      materialise_block_symbols(project)
      find: list[Finding] = []
      seen: set[str] = set()
      ctx = compiled if compiled is not None and "cells" in compiled else None
      if ctx is None:
          from .schematic import compile_hierarchy
          try:
               ctx = compile_hierarchy(document)
          except TopologyError as exc:
               _add(find, seen, Finding("ERC-14", str(exc), where="compile",
                                        fix="resolve the structural error, then re-run ERC"))
               ctx = None
      cells = ctx["cells"] if ctx else [{
      # … function continues

 One place it is called: kubara/project/erc.py, line 557
  for result in (run_erc(doc), run_drc(doc)):

 On screen: Project Lab → “Check + simulate” (Figure 8, mark 1).

The Science Inside Kubara Circuits  40

## The Science Inside Kubara Circuits (Donatien), page 41: 12. Where the buttons are
 12. Where the buttons are
 Red numbers match the “On screen” lines in the entries. To use these pages with results,
 start the backend as described in the project README.

 Figure 1. Engine Lab. 1: Run analysis.

 Figure 2. Physics Lab. 1: Solve + heat map; 2: Integrate noise; 3: Compute.

The Science Inside Kubara Circuits  41

## The Science Inside Kubara Circuits (Donatien), page 42: Figure 3. PCB Lab. 1: Solve trace width; 2: Build + route + DRC; 3: Get fab file
 Figure 3. PCB Lab. 1: Solve trace width; 2: Build + route + DRC; 3: Get fab files.

 Figure 4. EM Lab. 1: Run bounces; 2: Sweep S1P + Touchstone; 3: Even/Odd modal view; 4: Pattern +
 FSPL; 5: Loop L (Rosa).

The Science Inside Kubara Circuits  42

## The Science Inside Kubara Circuits (Donatien), page 43: Figure 5. Logic Lab. 1: Generate truth table.
 Figure 5. Logic Lab. 1: Generate truth table.

 Figure 6. HDL Lab. 1: Run simulation; 2: Download .vcd.

The Science Inside Kubara Circuits  43

## The Science Inside Kubara Circuits (Donatien), page 44: Figure 7. Automation Lab. 1: Run study; 2: Optimise; 3: Fault scan; 4: Nearest E
 Figure 7. Automation Lab. 1: Run study; 2: Optimise; 3: Fault scan; 4: Nearest E24; 5: Reliability; 6:
 Stress.

 Figure 8. Project Lab. 1: Check + simulate.

The Science Inside Kubara Circuits  44

## The Science Inside Kubara Circuits (Donatien), page 45: 13. Sound technology for Africa: culture
 13. Sound technology for Africa: culture
 and environment
 Good technology is judged by the people and places it serves. The ideas below are
 suggestions for student work. Each one needs talking with users and measuring in the field.

 Start with listening
 Ask farmers, teachers, artists and repairers what fails today. Design with them and in their
 language.

 Design for repair
 Prefer parts that can be found locally and replaced by hand. Publish the schematic and a
 fault guide.

 Use energy with care
 Estimate every load, then test sleep current and battery life. A smaller load needs a smaller
 panel and battery.

 Reduce e-waste
 Derate parts, protect against heat, dust and moisture, and plan what happens to batteries at
 end of life.

 Sound and heritage
 Filters, amplifiers and spectrum analysis can help record and study music, poetry and oral
 history. Ask permission and credit the people recorded.

 Respect radio and safety rules
 Check national licensing before transmitting. Mains and high-energy batteries need qualified
 supervision.

 Four small projects
 1. An RC audio filter for a school speaker: predict it with AC analysis, then measure it.
 2. A solar lamp: battery runtime, LED current and part stress.
 3. A radio link between two buildings: free-space loss, then compare with measured signal.
 4. A repairable sensor node: fault scan, heat check and PCB design rules.

The Science Inside Kubara Circuits  45

## The Science Inside Kubara Circuits (Donatien), page 46: 14. Standards, constants and what is still
 14. Standards, constants and what is still
 open
 Referred to in the code
 IEC 60063 preferred values; IEEE 1364 (Verilog, subset, and VCD); IPC-2141 (stripline);
 CODATA physical constants; MIL-HDBK-217F style reliability arithmetic. Referring to a
 standard does not mean the app is certified against it.

 File formats
 SPICE netlist, Gerber RS-274X, Excellon, Touchstone, VCD, CSV, JSON, SVG and PDF.

 Not yet in this version
 Resistor colour bands (IEC 60062), realistic component view, full multi-pin parts in the main
 editor, statistical-jitter bit error rate, absolute shielding effectiveness and near/far crosstalk
 direction calibration.

 A study method
 For each entry: predict by hand, run the app, measure a real circuit, then explain the
 differences.

The Science Inside Kubara Circuits  46
