# Kubara Circuits (0.17)
How to use: Tools, Kubara Circuits. Pick a part, tap the sheet, join pins with Wire, add Ground, press Run. Tabs: Schematic, PCB Layout, Instruments (oscilloscope, multimeter, function generator, supply, logic analyser), Circuit Craft (breadboard, stripboard, perfboard with Auto-build and a comparator against the schematic), SPICE Netlist. Other screens: engine-lab, logic-lab, model-library, project-lab, automation-lab, hdl-lab, pcb-lab, physics-lab, em-lab. A .kubara file in the chat has an "Open in Kubara" button.
What the assistant can do itself: design_circuit (netlist to schematic, waveforms, PCB, Gerbers, .kubara, report with a PASS or FAIL verdict) and kubara_lab (every server lab; call it with an empty path for the list, which is read from the code). It cannot tap or drag on the screens in your browser, so breadboard building and the bench knobs are yours to work.
How it is built: circuit_engine/kubara is the engine, circuit_engine/backend the lab servers, circuit_engine/worker.py runs one request in its own process, circuits.py serves it, apps/kubarac are the screens, designer.py and agent.py are what the assistant uses.
Known limits: op-amps, NE555, 74HC00 and motors are typical-value models in this engine (not in Kubara Lab scripts). A 555 netlist line is 'Y1 gnd trig out reset ctrl thres disch vcc NE555'. The PCB uses default footprints: check pin order. At most 5000 points and 50000 time steps. No switching-regulator or microcontroller simulation.
Common problems: "singular matrix" means a floating node or no ground. "unknown parameter" means the .model line has a parameter the engine does not implement: remove it. In a source write DC value first, then AC and the AC size.
The older Circuit animator (live moving current) is still in Tools and opens .circuit files.

## New in 0.17
- Working parts: LM741 op-amp, NE555 (astable and monostable), 74HC00 logic, DC motor, switch and potentiometer. They are typical-value teaching models, not maker macromodels.
- PCB tab: Route by hand. Tap pads, add vias and change layers, delete, undo, or load the automatic route. The design-rule check and Gerber files use the copper you drew. Hand copper is not saved in the project file.
- Studio Studies: noise spectrum and DC Monte Carlo over part tolerances. Noise from transistors, op-amps, timers, gates and motors is not modelled.
- Menus open, Ctrl+K searches, parts can be dragged onto the sheet, and there is a switch open/close button.
