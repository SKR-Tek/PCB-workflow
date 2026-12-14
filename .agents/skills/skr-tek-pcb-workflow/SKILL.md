---
name: skr-tek-pcb-workflow
description: >-
  Master orchestrator for SKR Tek's enterprise AI-assisted KiCad 10 PCB design workflow (Phases 0-6).
  Enforces A4 hierarchical schematics (e-con Rev 0.7 adapted + KLC), CERN-style stage-gate PDF sign-off reports,
  direct AI baseline routing with Human Lock-as-Reviewed manual re-routing, interactive Stop-and-Ask SI/EMC/analog
  audits (Analog Devices, Toradex, NASA, azonenberg), and JLCPCB Economic PCBA vs. India DNP cost arbitrage
  (Robu.in, Robocraze, OnlyScrews). Always load this skill first for any SKR Tek PCB or hardware design project.
---

# SKR Tek Master PCB Design Workflow (KiCad 10 + JLCPCB Economic + India DNP)

This skill is the **authoritative orchestrator** for all PCB hardware projects. Whenever any sub-skill conflicts with this document or its `references/` files, **this skill wins**.

## 1. Hard Precedence & Global Non-Negotiables

1. **Datasheet Truth Over Memory:** `datasheets` always overrides model memory for pinouts, absolute maximum ratings, thermal pads, power sequencing, and chip errata.
2. **KiCad 10 Native Workflow:** Strictly **A4 Landscape** (`297 x 210 mm`) hierarchical schematics. Never apply legacy OrCAD rules (no Size B sheets, no `_M` diff-pair suffix, no Ghostscript dummy printer, no `.DSN`/`.LST` exports).
3. **Zero Silent ERC/DRC Suppressions:** Every `ERC = 0` or `DRC = 0` claim must be backed by `kicad-cli` output with an explicit waiver table. Never hide errors with fake `No Connect` flags or rule silencing.
4. **RefDes Freeze After Phase 2:** Once Phase 2 schematics are signed off, **never re-annotate from scratch** — incremental annotation only (back-annotation allowed only at final release if approved).
5. **Mandatory Stage-Gate PDFs:** No phase may advance without generating its required PDF report (with a **Changes Made** diff log and **Tech Lead Sign-Off** block) and receiving explicit human sign-off.
6. **Authorized India Local Vendors Only:** Price and source local DNP/mechanical parts **strictly** from **Robu.in**, **Robocraze**, and **OnlyScrews**. Never quote Mouser/Element14/DigiKey for India purchasing.

---

## 2. Sub-Skill Routing & Fencing Matrix

Only invoke the sub-skills permitted in the active phase:

| Phase | Permitted Sub-Skills | Mandatory Reference File(s) to Load |
| :--- | :--- | :--- |
| **Phase 0: Mechanical & Pin-Mux Freeze** | `kicad-new-board`, `datasheets` | `references/schematic-standards-and-checklists.md` |
| **Phase 1: Architecture & Cost Lock** | `pcb-part-selection`, `lcsc`, `jlcpcb`, `datasheets`, `spice`, `pcb-power-supply`, `pcb-battery-power` *(battery boards only)*, `digikey` *(parametric fallback only)* | `references/phase-gate-report-templates.md` |
| **Phase 2: A4 Hierarchical Schematics** | `kicad-new-board`, `kicad`, `datasheets`, `spice`, `bom`, `kicad-board-review` *(ERC gate only)*, `pcb-power-supply`, `pcb-battery-power` *(if applicable)* | `references/schematic-standards-and-checklists.md`, `references/phase-gate-report-templates.md` |
| **Phase 3: Placement & AI Baseline Routing** | `kicad`, `jlcpcb`, `pcb-power-supply`, `emc` *(stackup/floorplan rules only)* | `references/layout-and-cam-checklist.md`, `references/si-emc-mixed-signal-audit.md` |
| **Phase 4: Post-Manual Audit (Interactive)** | `kicad-board-review`, `emc`, `pcb-dfc-dfa`, `datasheets` | `references/si-emc-mixed-signal-audit.md`, `references/layout-and-cam-checklist.md`, `references/phase-gate-report-templates.md` |
| **Phase 5: Manufacturing Release** | `jlcpcb`, `lcsc`, `bom`, `pcb-dfc-dfa`, `kicad` | `references/layout-and-cam-checklist.md`, `references/phase-gate-report-templates.md` |
| **Phase 6: Bring-Up & ECO Loop** | `pcb-bringup-debug`, `datasheets` | `references/phase-gate-report-templates.md` |

---

## 3. JLCPCB Economic PCBA & India DNP Arbitrage Rules

### A. JLCPCB Economic Tier-Trap Guardrails (Enforce in Phases 1, 3, 5)
Prevent accidental upgrades from **Economic PCBA** ($8.18 setup + $1.53 stencil) to **Standard PCBA** ($25.56–$51.12 setup):
* **Single-Sided SMT Only:** 100% of JLCPCB-populated components MUST sit on the **Top (`F.Cu`)** layer. Zero populated SMD or THT parts on Bottom (`B.Cu`).
* **Part Tier Priority:**
  1. **JLCPCB Basic** ($0 feeder fee) — default for all passives, standard diodes, transistors, common ICs.
  2. **JLCPCB Preferred Extended** ($0 feeder fee) — second choice before any paid Extended part.
  3. **JLCPCB Extended** ($3.07 feeder fee per unique part) — allowed ONLY when functionally required and approved by Tech Lead.
* **THT Labor Trap:** Any THT part assembled by JLCPCB triggers **$3.58 hand-soldering labor + $0.0164/joint** on top of Extended fees. Default all THT connectors, headers, switches, relays, and terminal blocks to **India DNP** unless Lead overrides.
* **Hard Physical Limits (Economic Tier):** No package smaller than `0402`; no IC pin pitch `< 0.4 mm`; no BGA pitch `< 0.5 mm`; no V-cut panels (single boards or mouse-bite panels <= 250x250 mm only); no gold fingers or castellated holes.

### B. India DNP Landed Cost Formula & Package Gate
Run `scripts/split_bom_arbitrage.py` in Phase 1 and Phase 5 using:

- `JLC_Landed_INR = ((LCSC_Unit_USD * Qty) + Extended_Fee_USD + THT_Labor_USD) * 93 * 1.30`
  *(Exchange rate: ₹93/USD; Effective customs BCD + SWS + IGST multiplier: 1.30; Extended_Fee_USD = 3.07 if Extended else 0; THT_Labor_USD = 3.58 + 0.0164 * Pins * Qty if THT else 0).*
- `India_Local_INR = (Vendor_Unit_INR * Qty) + Allocated_Shipping_INR`

Mark a part `DNP` (India-sourced) **ONLY if ALL THREE pass**:
1. **Authorized Stock:** Available from **Robu.in**, **Robocraze**, or **OnlyScrews** (mechanical hardware is ALWAYS OnlyScrews / excluded from JLC BOM).
2. **Cost Advantage:** `India_Local_INR < JLC_Landed_INR`.
3. **Hand-Solderability Gate:**
   - **PASS (DNP Allowed):** THT parts, connectors, headers, switches, terminal blocks, relays, fuses, modules, displays, electrolytic caps, mechanicals, SOIC, SOT-23, TO-252, and SMD passives `>= 0603`.
   - **BLOCK (Force JLCPCB PCBA unless Tech Lead overrides):** QFN, DFN, BGA, WLCSP, LGA, `0402`, `0201`, and fine-pitch (`< 0.5 mm`) LQFP/TSSOP.

### C. KiCad 10 Native Design Variants
Configure two native variants inside KiCad 10:
* `JLCPCB_PCBA`: All Robu.in, Robocraze, and OnlyScrews parts marked `DNP` (`--variant JLCPCB_PCBA --no-dnp`).
* `FULL_ASSEMBLED`: All populated parts active (used for full BOM costing, 3D STEP/PDF checks, and bring-up docs).

---

## 4. Phase-by-Phase Execution Protocol

### Phase 0: Mechanical & Pin-Mux Freeze
1. Define board outline (mm), mounting holes (M2/M3 for OnlyScrews standoffs), mechanical keepouts, and external connector edge positions.
2. Create and export the MCU/FPGA **Pin-Mux Assignment CSV** (verifying zero SPI/I2C/UART/ADC/PWM conflicts; obey chip errata such as STM32 JTRST).
3. **STOP GATE:** Obtain Hardware Lead + Firmware Lead sign-off before Phase 1.

### Phase 1: Architecture, Power Tree & Cost Lock
1. Design system block diagram, power tree (current/thermal margins), reset/clock tree, and analog/digital ground partitioning.
2. Select parts obeying JLCPCB Basic -> Preferred Extended -> Extended priority (respecting `max_jlc_extended_parts` in `.kicad-happy.json`) and run `scripts/split_bom_arbitrage.py`.
3. Run `spice` sanity simulations on risky analog front-ends, filters, and regulators.
4. **BLOCKING GATE (Halt on any non-zero exit code):**
   - `python .agents/skills/pcb-part-selection/scripts/part_gate.py --bom-csv <bom.csv> --config .kicad-happy.json` (enforces MLCC voltage derating, resistor power derating, and `Alternate_MPN` / `AVL` in `industrial` profile)
   - `python .agents/skills/skr-tek-pcb-workflow/scripts/split_bom_arbitrage.py <bom.csv> --qty <N> --out-dir bom_outputs`
5. Generate **`P1_Architecture_Cost_Report.pdf`** using `references/phase-gate-report-templates.md`.
6. **STOP GATE:** Tech Lead reviews and signs off architecture, $3 Extended parts, and India DNP list.

### Phase 2: A4 Hierarchical Schematics (`ERC = 0`)
1. **MANDATORY:** Read `references/schematic-standards-and-checklists.md` completely before creating or editing sheets.
2. Build strictly **A4 Landscape** hierarchical sheets in the `P<No>_<NAME>` sequence, with **Page 1 (`P02_SYSTEM_ARCHITECTURE` or Root Sheet)** displaying the locked color-coded Architecture Block Diagram + compact spec summary.
3. Enforce net naming (`VCC_`, `XTAL_`, `RST_`, `CLK_`, `n` active-low, `_P`/`_N` diff pairs, serial-path suffixes), color-coded HW/Layout/SW notes, impedance callouts, strapping truth tables, and DFT provisions (test points on power/reset/programming + extra GND test points + 0-ohm rail jumpers).
4. **BLOCKING GATE (Halt on any non-zero exit code):**
   - Dot-source `. .\scripts\set_kicad_env.ps1`
   - `kicad-cli sch erc --severity-all --format json -o erc.json <root.kicad_sch>` (`ERC = 0`, zero hidden waivers)
   - `python .agents/skills/pcb-part-selection/scripts/bom_check.py <root.kicad_sch> --config .kicad-happy.json` (stock, local datasheets, MLCC/resistor derating, and `industrial` AVL check)
   - Sync initial `.kicad_pcb` and run `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json` (orphan R/C nets, missing CS/RST/EN/BOOT pull-ups, diode polarity)
   - `python .agents/skills/skr-tek-pcb-workflow/scripts/split_bom_arbitrage.py <bom.csv> --qty <N>`
5. Verify every applicable item in `references/schematic-standards-and-checklists.md` (e-con Sec 5 + azonenberg + KLC).
6. Generate a **separate PDF report for EVERY hierarchical sheet** (`P2_Sheet_<Name>_Report.pdf`).
7. **STOP GATE:** Tech Lead signs off every sheet PDF. RefDes numbering is now frozen (incremental annotation only).

### Phase 3: Placement, AI Baseline Routing & Manual Re-Routing
1. **MANDATORY:** Read `references/layout-and-cam-checklist.md` and `references/si-emc-mixed-signal-audit.md` (floorplanning section).
2. **Pre-Route KLC Gate:** Run `.\scripts\run_klc_gate.ps1` (halts on non-zero exit) and copy selected `templates\*.kicad_dru` into `<project>.kicad_dru`.
3. Import netlist, apply 4-layer stackup (`Sig/Pwr - GND - GND/Pwr - Sig`) with `In1.Cu`/`In2.Cu` declared `(type power)`. Place all JLCPCB-populated components on **Top (`F.Cu`)** only, separating quiet analog zones from switching SMPS and high-speed digital zones.
4. **Critical-Net Lock Before Autorouting:** Manually route and Lock (`L`) all critical net classes (`Power`, `Buck`/`LX`/`FB`, `Analog`/`RTD`, `USB_90E`, `XTAL`/`RF`) BEFORE invoking `freerouting.exe` (`--router.autorouter.ignore_net_classes=GND`) on low-speed digital nets.
5. **BLOCKING GATE (Halt on any non-zero exit code):**
   - `python .agents/skills/skr-tek-pcb-workflow/scripts/check_manual_routes.py <board.kicad_pcb>` (exits `1` if any critical net class track/via is unlocked or violated; add `--strict` before Phase 4 after manual re-routing)
   - `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json -o drc.json <board.kicad_pcb>` (`0` errors, `0` unconnected pads)
   - `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json`
6. Commit and tag Git baseline: `git tag -a <rev>-phase3-ai-baseline -m "Phase 3 AI baseline (0 unconnected)"`.
7. Generate **`P3_Placement_Routability_Report.pdf`**.
8. **HUMAN MANUAL PASS:** Engineer walks every remaining AI trace, deletes the AI route, manually re-routes cleanly, presses **`L` (Lock)**, and re-runs `check_manual_routes.py <board.kicad_pcb> --strict` (must exit `0`).

### Phase 4: Post-Manual Audit (SI, EMC, Analog & DFM) — Interactive Stop-and-Ask
1. **MANDATORY:** Read `references/si-emc-mixed-signal-audit.md` and `references/layout-and-cam-checklist.md`.
2. **BLOCKING GATE (Halt on any non-zero exit code):**
   - `python .agents/skills/skr-tek-pcb-workflow/scripts/check_manual_routes.py <board.kicad_pcb> --strict`
   - `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json -o drc.json <board.kicad_pcb>` (`0` errors, `0` parity, `0` unconnected)
   - `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json`
   - `python .agents/skills/kicad/scripts/analyze_schematic.py <root.kicad_sch> --output sch.json` & `python .agents/skills/kicad/scripts/analyze_pcb.py <board.kicad_pcb> --full --schematic sch.json --output pcb.json`
   - `python .agents/skills/emc/scripts/emc_rules.py --schematic sch.json --pcb pcb.json --config .kicad-happy.json` (ESD/TVS proximity & <= 1.5 mm stub, zero `In1.Cu` signal tracks, RF/XTAL keepout)
   - `python .agents/skills/pcb-part-selection/scripts/part_gate.py --bom-csv <bom.csv> --config .kicad-happy.json`
3. Generate `KiRI`/`kidiff` visual diff against `<rev>-phase3-ai-baseline` and audit manually routed traces for analog crosstalk ("talkback"), parallel aggressor-victim coupling, reference-plane splits, switching loop area, decoupling via inductance, impedance/skew, thermal relief/tombstoning, QFN paste, MLCC edge-stress clearance, and India DNP hand-solder/tweezer clearance.
4. **MANDATORY INTERACTIVE STOP-AND-ASK LOOP:** For EVERY detected risk that could break electrically, thermally, or mechanically, **STOP** and output:
   - **Risk ID & Location:** Net / Component / Layer / (X, Y)
   - **What Will Break:** Concrete failure mode
   - **Physics / Manufacturing Reason:** Root cause
   - **Proposed Best Fix:** Actionable copper/part modification
   - **Prompt:** *"Approve this fix, or provide your counter-plan?"*
   Wait for Tech Lead's decision before recording the resolution. Do not silently modify manual copper.
5. Export **1:1 scale footprint/silkscreen PDF** for physical paper verification with Robu.in/Robocraze/OnlyScrews parts.
6. Generate **`P4_Design_Evaluation_Report.pdf`** (risk resolution table, visual diff summary, `DRC = 0` & schematic-parity proof).
7. **STOP GATE:** Tech Lead confirms 1:1 paper check passed and signs off `P4_Design_Evaluation_Report.pdf`.

### Phase 5: Manufacturing Release (CM-Agnostic + JLCPCB Economic / India DNP)
1. **BLOCKING PRE-RELEASE GATE (Halt on any non-zero exit code):**
   - `.\scripts\run_klc_gate.ps1`
   - `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json -o drc.json <board.kicad_pcb>`
   - `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json`
2. Run KiCad 10 exports / `jobset` (with `--variant JLCPCB_PCBA` and `--variant FULL_ASSEMBLED`) into `production_release/`:
   - Gerbers + Excellon PTH/NPTH drills (`gerbers/` + `<PROJECT>_Gerbers.zip`)
   - IPC-D-356 netlist (`<PROJECT>.d356`)
   - ODB++ (`<PROJECT>_odb.zip`) AND/OR IPC-2581 (`<PROJECT>_ipc2581.xml`)
   - Rotation-verified CPL (`JLCPCB_CPL.csv`), BOM with `Alternate_MPN` / `AVL` (`JLCPCB_Economy_PCBA_BOM.csv`), `India_Local_DNP_BOM.csv` (`split_bom_arbitrage.py`), India-DNP `iBOM`, and `F.Fab` fabrication + assembly PDFs + 3D PDF.
3. **BLOCKING RELEASE GATE (Halt on any non-zero exit code):**
   - `python .agents/skills/kicad/scripts/fab_release_gate.py --schematic sch.json --pcb pcb.json --gerbers gerbers.json --release-dir production_release --config .kicad-happy.json --text`
4. Generate **`P5_Release_Manufacturing_Report.pdf`**.
5. **STOP GATE:** Human verifies pin-1 orientation in CM 3D/DFM previewer, confirms Economic PCBA tier in checkout, and signs off `P5_Release_Manufacturing_Report.pdf`.

### Phase 6: Post-Fab Bring-Up, Debug & ECO Loop
1. Generate **`P6_Bringup_Checklist.pdf`** tied directly to Phase 2 test points and 0-ohm rail jumpers:
   - Bare/JLC-populated rail-to-GND resistance checks (unpowered)
   - Current-limited bench-supply bring-up order & target voltages/ripple
   - Step-by-step India DNP hand-soldering order (low-profile SMD -> THT connectors/modules -> OnlyScrews standoffs)
   - SWD/UART flash & functional verification
2. Log every bodge wire, value change, or hardware bug into `ECO_Log.md` to seed Phase 1 of the next revision (`E1`, `E2`, ...).

---
<!-- SKR-TEK-PHASE-FENCE -->
## SKR Tek Phase Fence
- **Scope:** Master orchestrator across Phases 0-6 (v3.0). Enforce unified `.kicad-happy.json` profile thresholds, blocking phase-gate scripts (halt on any non-zero exit code), fresh sessions per phase, local Freerouting CLI (no custom Python autorouters), raw-netlist sanity checks, CM-agnostic release artifacts, and India DNP + JLCPCB Economic PCBA cost arbitrage.
