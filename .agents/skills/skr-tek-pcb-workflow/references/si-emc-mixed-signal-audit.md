# SKR Tek SI, EMC & Mixed-Signal Post-Manual Audit Guide

*Distilled from Analog Devices Mixed-Signal PCB Layout Design, Toradex High-Speed Layout Design Guide, NASA High-Speed PCB Design Guide, and azonenberg/pcb-checklist. Drives Phase 3 floorplanning and Phase 4 interactive auditing.*

---

## 1. Mandatory Phase 4 Automated Gates & Interactive "Stop-and-Ask" Protocol

During Phase 4, the AI first runs the **blocking automated gates** (any non-zero exit code halts progression):
1. `python .agents/skills/skr-tek-pcb-workflow/scripts/check_manual_routes.py <board.kicad_pcb> --strict` (all critical & reviewed nets locked)
2. `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json -o drc.json <board.kicad_pcb>` (`0` errors, `0` parity, `0` unconnected)
3. `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json` (`0` `In1.Cu` signal tracks, `0` active `B.Cu` SMDs, courtyard/THT/DFT/MLCC flex checks)
4. `python .agents/skills/emc/scripts/emc_rules.py --schematic sch.json --pcb pcb.json --config .kicad-happy.json` (ESD/TVS proximity & `<= 1.5 mm` stub, zero `In1.Cu` signal tracks, antenna/crystal keepout presence; references `.agents/skills/emc/references/mixed-signal-grounding.md`, `immunity-esd-eft.md`, and `rf-wireless-crystal.md`)
5. `python .agents/skills/pcb-part-selection/scripts/part_gate.py --bom-csv <bom.csv> --config .kicad-happy.json` (derating & industrial AVL second-source check)

Next, the AI audits the **human-routed** `.kicad_pcb`. The AI must **NEVER silently alter manual routes**. Whenever a real electrical, SI, EMC, thermal, or DFM risk is detected, STOP and present each risk in this exact structure:

```markdown
### [RISK-XX] <Short Title> — Severity: CRITICAL | HIGH | MEDIUM
- **Location:** Net(s) `<net_name>`, Component(s) `<refdes>`, Layer `<layer>`, Coord `(X, Y) mm`
- **What Will Break:** <Exact functional, accuracy, EMI, or reliability failure>
- **Physics / Manufacturing Reason:** <Return path, inductive coupling, loop area, impedance, or fab cause>
- **Proposed Best Fix:** <Exact routing/plane/component change>
- **Decision Needed:** Approve this fix, or reply with your counter-plan?
```

Log every approved fix and every custom Tech Lead counter-plan inside `P4_Design_Evaluation_Report.pdf`.

---

## 2. 4-Layer Mixed-Signal Stackup & Return-Path Discipline (Analog Devices + Toradex)

* **Preferred SKR Tek 4-Layer Stackup (JLCPCB JLC04161H-7628 or 3313):**
  - **L1 (`F.Cu`):** Components (Top-side SMT), Critical Signals, Analog Front-End, Short Local Power
  - **L2 (`In1.Cu`):** **Unbroken Solid GND Reference Plane** (Primary return plane for L1 signals)
  - **L3 (`In2.Cu`):** Secondary Solid GND Plane + Routed Power Polygons (keep high-speed return paths unbroken)
  - **L4 (`B.Cu`):** Low-speed Signals / Secondary Power (NO populated components for JLCPCB Economy)
* **Unified Partitioned Ground vs. Split Ground Trap:**
  - Prefer a **single solid unbroken GND plane on L2** with strict spatial partitioning (Analog zone separated from Digital/SMPS zones) so high-frequency return currents naturally stay directly beneath their signal traces without crossing a slot.
  - **NEVER route any digital, clock, or high-speed trace across a ground-plane split/slot.** Crossing a split forces a massive return-current loop, creating an EMI slot antenna and severe analog noise injection.
  - Where explicit AGND/DGND separation is mandated by a datasheet, connect them at a **single low-impedance star point** right beneath the ADC/mixed-signal IC—and verify zero traces cross the gap.

---

## 3. Analog Crosstalk ("Talkback") & Sensitive Front-End Audit (Phase 4)

Check every manually routed analog and high-impedance trace for:
* **Parallel Aggressor-Victim Runs (Crosstalk / Talkback):**
  - Flag any analog/ADC/reference trace running parallel to clocks, SPI/I2C, PWM, or SMPS switching nodes on the same layer **or directly vertically overlapping on adjacent layers**.
  - Enforce **`>= 3W` spacing** (3x trace width edge-to-edge) between signal lines, and **`>= 5W` (or grounded guard trace with stitched vias)** between noisy digital aggressors and high-impedance analog inputs (`INA849`, `OPA2197`, `ADS8638`, `AD5941`, op-amp summing nodes).
* **Summing Node & Reference Hygiene:**
  - Keep op-amp inverting input nodes and feedback resistors physically tiny to minimize parasitic capacitance (prevents peaking/oscillation).
  - Keep voltage reference (`VREF`) traces short, wide, shielded by GND, and decoupled directly at the ADC pin.
* **Piezo / Microphonic MLCC Noise:** Flag high-K ceramic capacitors (`X5R`/`X7R`) placed in sensitive analog signal paths (filter/AC-coupling)—recommend `C0G/NP0` dielectric instead.
* **Guard Rings:** Verify guard rings around ultra-high-impedance sensing inputs are tied to the proper low-impedance driven guard or quiet AGND (with soldermask removed only if leakage-critical).

---

## 4. Switching Power Supply & Decoupling Loop Audit

* **SMPS Hot Loop Minimization:** Measure the copper loop area of the high-$di/dt$ switching path (Input Cap -> High-Side/Low-Side Switch -> Input Cap GND). Flag any skinny trace, long return path, or via detour in the hot loop.
* **Switch-Node (`SW`) Area:** Keep the `SW` copper pour compact (wide enough for current, small enough to avoid radiating E-field capacitive coupling into nearby analog traces). Keep inductors away from sensitive analog loops and never route sensitive traces *under* unshielded inductors.
* **Feedback (`FB`) Trace Routing:** Verify buck/boost `FB` divider sits right next to the regulator IC, routed far away from the `SW` node and inductor magnetic field.
* **Via Stitching & Ground Bounce:** Confirm adequate GND stitching vias along board perimeter (`lambda/20` spacing or every `5–10 mm`), adjacent to every layer-transition via of high-speed signals (within `1–2 mm` so return current follows seamlessly), and around high-current connector GND pins.

---

## 5. High-Speed Digital & Differential Pair Audit (Toradex + NASA)

* **Differential Pairs (`_P`/`_N` — USB, MIPI, Ethernet, LVDS, Diff ADC):**
  - Verify tight intra-pair coupling, correct target impedance (`90 ohm` USB, `100 ohm` LVDS/Ethernet) calculated with JLCPCB stackup + soldermask, and intra-pair skew matched within spec (e.g., `<= 5 mil` / `0.127 mm` for high-speed pairs).
  - Verify symmetric via transitions with paired GND return vias.
  - Flag reference-plane cutouts if needed under oversized connector pads to prevent impedance drops.
* **Via Limit & Stubs:** Flag signal lanes exceeding 2 layer-transition vias unnecessarily; watch for dangling stub branches on high-speed buses.
* **ESD Diode Placement:** Verify TVS/ESD diodes sit **directly in the signal path** at the connector entry (flow-through routing—never on a long T-stub), with a very short, wide via path straight to L2 GND.
* **Crystal / Oscillator Layout:** Verify crystal + load caps sit tightly next to MCU `XTAL` pins, enclosed by a local quiet GND island stitched directly to the MCU's adjacent GND pin, with **zero unrelated traces routed beneath the crystal**.
