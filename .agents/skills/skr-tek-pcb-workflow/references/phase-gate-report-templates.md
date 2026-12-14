# SKR Tek Phase-Gate PDF Report Templates

*Modeled after CERN OSPO PCB Flow (PDR -> CDR -> FDR -> PRR) for formal Technical Lead verification and sign-off. Every PDF report must include a **Changes Made Log** and a **Technical Lead Sign-Off Block**.*

---

## Standard Header & Sign-Off Block (Required on ALL PDFs)

### Header Metadata
- **Company:** SKR Tek
- **Project / Board:** `<Project_Name> — <Board_Name>`
- **Document ID & Phase:** `<P1 | P2_Sheet_<Name> | P3 | P4 | P5 | P6>`
- **Hardware Revision:** `<E0-01>` (linked to Git commit hash `<short_sha>`)
- **Date & Author:** `<YYYY-MM-DD>` | Prepared by AI Workflow + `<Engineer_Name>`

### Mandatory Changes Made Diff Table (Every Report)
| Change ID | Item / Sheet / Net | Previous State | Updated State | Engineering Rationale |
| :--- | :--- | :--- | :--- | :--- |
| CHG-01 | ... | ... | ... | ... |

### Mandatory Technical Lead Sign-Off Block (Footer of Every PDF)
| Role | Name | Status | Signature / Approval Date | Comments / Conditions |
| :--- | :--- | :--- | :--- | :--- |
| **Hardware Technical Lead** | | `[ ] APPROVED` / `[ ] REVISE` | | |
| **Co-Founder / Peer Reviewer** | | `[ ] APPROVED` / `[ ] REVISE` | | |
| **Firmware Lead** *(Phases 0, 2, 6)* | | `[ ] APPROVED` / `[ ] N/A` | | |

---

## 1. Phase 1 PDF: `P1_Architecture_Cost_Report.pdf` (PDR Gate)
1. **Executive Summary & System Specs:** Target specs, interfaces, mechanical envelope (from Phase 0).
2. **Locked Architecture Block Diagram:** Color-coded system diagram (ready to place on Schematic Page 1).
3. **Power Tree & Thermal Budget:** Rail-by-rail input/output voltage, max/typical load current, regulator efficiency, dissipation (W), sequencing.
4. **Key Component Selection, Derating & SPICE Validation:** Rationale for MCU, AFE/ADC, power ICs; embedded SPICE plots & margins; **blocking exit-0 proof** from `python .agents/skills/pcb-part-selection/scripts/part_gate.py --bom-csv <bom.csv> --config .kicad-happy.json` (MLCC voltage derating, resistor power derating, and `Alternate_MPN` / `AVL` in `industrial` profile).
5. **JLCPCB Economic vs. India DNP Cost Breakdown:**
   - Total JLCPCB Basic count, Preferred Extended count, Paid Extended count ($3.07 each + justification), verified against `max_jlc_extended_parts` via `split_bom_arbitrage.py` (exit `0`).
   - India DNP parts table (Robu.in / Robocraze / OnlyScrews prices vs. JLC Landed INR @ ₹93/USD × 1.30) + Hand-Solderability verification.
   - Estimated unit landed cost at target build qty.
6. **Changes Made Log & Tech Lead Sign-Off Block.**

---

## 2. Phase 2 PDFs (One Per Hierarchical Sheet): `P2_Sheet_<SheetName>_Report.pdf` (CDR Gate)
*Generated individually for EVERY A4 hierarchical sheet once `ERC = 0` is achieved.*
1. **Sheet Overview & Function:** Purpose of sheet, hierarchical inputs/outputs, voltage/ground domains.
2. **Embedded Vector Schematic Page:** Full A4 schematic render of this sheet.
3. **Circuit Design Calculations:** Resistor dividers, filter cutoffs, op-amp gains, inductor/cap sizing, derating margins.
4. **Sheet BOM & Sourcing Table:** `RefDes | Value | Footprint | MPN | LCSC | JLC Tier | Source (JLC / Robu / Robocraze / OnlyScrews) | DNP`.
5. **Sheet Review Checklist Audit:** Pass/Fail/N/A table covering applicable items from `references/schematic-standards-and-checklists.md` (Electrical, Safety/EMC, BOM optimization, DFT test points).
6. **ERC = 0 & Blocking Sanity Gate Proof:** Exact `kicad-cli sch erc` summary (`Errors: 0`, `Warnings: X`), explicit **Waiver Justification Table** (`None` if 0 waivers), plus **exit-0 proof** from `bom_check.py <root.kicad_sch> --config .kicad-happy.json`, `scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json`, and `split_bom_arbitrage.py` (halt on any non-zero exit).
7. **Changes Made Log & Tech Lead Sign-Off Block.**

---

## 3. Phase 3 PDF: `P3_Placement_Routability_Report.pdf` (Pre-Manual Routing Gate)
1. **Stackup, KLC QA & DRC Rule Lock:** 4-layer stackup parameters, impedance widths/gaps, `.\scripts\run_klc_gate.ps1` exit-0 proof, and `templates\*.kicad_dru` JLCPCB Economic DRC confirmation.
2. **Floorplan & Placement Map:** Top (`F.Cu`) and Bottom (`B.Cu`) placement renders proving **0 populated Bottom components**, mechanical keepouts, and analog/digital/power zoning.
3. **AI Baseline & Critical-Net Lock Proof:** Proof of `0 unconnected pads` (`kicad-cli pcb drc --schematic-parity --refill-zones`), Git tag (`<rev>-phase3-ai-baseline`), **exit-0 proof** from `check_manual_routes.py <board.kicad_pcb>` (all critical net classes locked; non-critical AI tracks/vias remain Unlocked prior to manual pass), and `audit_netlist_sanity.py` exit `0`.
4. **Manual Engineer Re-Routing Priority List:** Ordered checklist of critical nets (SMPS hot loops -> Analog/AFE -> Crystals/Clocks -> Diff pairs -> General digital) to delete, manually re-route, and Lock (`L`).
5. **Changes Made Log & Tech Lead Sign-Off Block.**

---

## 4. Phase 4 PDF: `P4_Design_Evaluation_Report.pdf` (FDR Gate — Post-Manual Audit)
1. **Manual Routing Traceability Proof:** Exit-0 output table from `python .agents/skills/skr-tek-pcb-workflow/scripts/check_manual_routes.py <board.kicad_pcb> --strict` (`Total Nets | 100% Human-Locked | Partially Edited | Untouched AI Routes`, halting on any unlocked critical or strict-mode net) + `KiRI`/`kidiff` visual diff highlights vs. `phase3-ai-baseline`.
2. **Interactive Risk Audit & Resolution Log:** Complete record of every `[RISK-XX]` raised during the Stop-and-Ask audit:
   - `Risk ID | Severity | Location | What Would Break | Physics Reason | AI Proposed Fix | Lead Decision (Approved / Counter-Plan) | Verification Status`.
3. **SI, EMC, Immunity & DFM/DFA Blocking Gate Results:** Exit-0 proofs from `emc\scripts\emc_rules.py` (ESD/TVS proximity & <= 1.5 mm stub, zero `In1.Cu` signal tracks, RF/XTAL keepouts), `scripts\audit_netlist_sanity.py` (DFT test points, MLCC flex keepout, THT clearance, courtyard overlaps), `part_gate.py --bom-csv` (derating + AVL), and Pass/Fail audit against `references/si-emc-mixed-signal-audit.md` and `references/layout-and-cam-checklist.md`.
4. **Final Automated Verification:** `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all` (`0` errors, `0` unconnected, `0` parity mismatches, exit `0`).
5. **1:1 Paper Footprint Verification Sign-Off:** Confirmation checkbox that Robu.in/Robocraze/OnlyScrews parts were physically checked on the 1:1 printout.
6. **Changes Made Log & Tech Lead Sign-Off Block.**

---

## 5. Phase 5 PDF: `P5_Release_Manufacturing_Report.pdf` (PRR Gate — Fab Release)
1. **CM-Agnostic Manufacturing Package Manifest & Release Gate Proof:** Exact filenames & SHA-256 hashes of Gerbers + Excellon drills, IPC-D-356 netlist (`.d356`), ODB++ (`.zip`) / IPC-2581 (`.xml`), CPL (1:1 parity), `JLCPCB_Economy_PCBA_BOM.csv` (with `Alternate_MPN` / `AVL` in industrial mode), `India_Local_DNP_BOM.csv`, India-DNP `iBOM`, fab/assembly PDFs, and 3D PDF — backed by **exit-0 output** of `fab_release_gate.py --schematic sch.json --pcb pcb.json --gerbers gerbers.json --release-dir production_release --config .kicad-happy.json --text` + `run_klc_gate.ps1` + `audit_netlist_sanity.py` (halt on any non-zero exit).
2. **JLCPCB Economic Tier-Trap Audit:** Explicit PASS/FAIL verification (Top-only SMT, no THT on JLC, pitch/package limits, no V-cut, asymmetric fiducials).
3. **Final Landed Cost Summary:** JLCPCB fab + PCBA + shipping + 30% duty estimate vs. India local order subtotals (Robu.in, Robocraze, OnlyScrews) + net INR savings from DNP arbitrage.
4. **JLCPCB 3D Preview & Pin-1 Orientation Check:** Confirmation of CPL rotation offsets verified in JLCPCB previewer.
5. **India DNP Kitting & Hand-Assembly Guide:** Placement map reference (`iBOM`) and exact component list for in-house soldering.
6. **Changes Made Log & Tech Lead Sign-Off Block.**

---

## 6. Phase 6 PDF: `P6_Bringup_Checklist.pdf` + `ECO_Log.md`
1. **Pre-Power Visual & Continuity Checks:** Pin-1 spot check, unpowered rail-to-GND resistance table (expected vs. measured).
2. **Staged Power-Up Sequence:** Current-limit settings, 0-ohm rail jumper install order, measured voltage/ripple vs. target table.
3. **India DNP Hand-Soldering Sequence:** Low-profile SMD -> THT connectors/switches/modules -> OnlyScrews standoffs & acrylic enclosure fit check.
4. **Functional & Firmware Smoke Tests:** SWD/UART detection, clock check, ADC/AFE baseline measurements, thermal camera hot-spot check.
5. **ECO Log Handoff:** Summary of bugs/bodges recorded in `ECO_Log.md` for next revision.
6. **Tech Lead Final Validation Sign-Off Block.**
