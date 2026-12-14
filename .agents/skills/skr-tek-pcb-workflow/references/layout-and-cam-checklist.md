# SKR Tek Layout, DFM/DFA & CAM Release Checklist

*Distilled from azonenberg/pcb-checklist (`layout-checklist.md`), grosdode/henrikh hand-assembly DFA guides, KiCad Library Conventions (KLC), and JLCPCB Economic PCBA specifications. Load during Phases 3, 4, and 5.*

---

## 1. JLCPCB Economic PCBA Tier-Trap Rules (Hard Gate)

| Rule | JLCPCB Economic Requirement | Consequence if Violated |
| :--- | :--- | :--- |
| **Populated Assembly Side** | **Top (`F.Cu`) ONLY** (0 populated parts on Bottom) | Forces Standard PCBA ($51.12 double-sided setup) |
| **Min Passive Package** | `>= 0402` (`0603` preferred for manual rework) | Triggers Standard PCBA or rejects |
| **Min IC Pin Pitch** | `>= 0.4 mm` (QFP/QFN), `>= 0.5 mm` (BGA) | Forces Standard PCBA |
| **Board / Panel Format** | Single board OR mouse-bite panel `<= 250 x 250 mm` (NO V-cut) | V-cut forces Standard PCBA |
| **Edge Features** | No gold fingers, no castellated holes | Forces Standard PCBA |
| **THT Assembly** | Avoid JLC THT population (costs $3.58 labor + $0.0164/joint) | Route THT parts to Robu.in / Robocraze India DNP |
| **4-Layer Trace/Space** | Target `>= 5 mil / 5 mil` (`>= 3.5 mil` min on 4L); vias `>= 0.3 mm` drill / `0.6 mm` pad (`0.2 / 0.45 mm` only if tight) | Tight features reduce yield and trigger extra fees |

---

## 2. Placement & Mechanical Checklist (Phase 3 & Phase 4)

* **Floorplan Zoning:** Group circuits cleanly into isolated zones: Power Input/SMPS, High-Speed Digital/MCU, Quiet Analog/AFE, and External I/O Connectors. Keep noisy SMPS inductors and switching nodes physically distant from ADCs, op-amps, and crystals.
* **KiCad 10 PCB Design Blocks:** Drop in pre-verified SKR Tek Design Blocks (USB-C/ESD, standard buck stages, SWD headers) before routing new copper.
* **Decoupling Placement:** Place decoupling capacitors directly at IC power pins on the same layer; use low-inductance side-via pairs (`[]8` geometry) straight to the ground/power plane. Never share a single high-inductance via across multiple decoupling caps.
* **Mechanical & Enclosure Clearances:**
  - Verify board outline, mounting hole diameters (M2/M3 for OnlyScrews), and standoff keepout rings (screw head + nut diameter + 0.5 mm margin) against enclosure specs.
  - Confirm cable/plug insertion clearance around USB-C, headers, and terminal blocks (no tall caps blocking plugs).
  - Confirm heatsink, fan, and tall module clearance; check 3D STEP/VRML models for zero collisions.
* **MLCC Mechanical Stress Protection:** Keep ceramic capacitors (`>= 0805` especially) clear of board edges, mounting holes, screw flex zones, and mouse-bite breakaway tabs; orient MLCC long axis parallel to potential flex axes.
* **India DNP Hand-Solder & Rework Clearance (`grosdode` DFA):**
  - Provide `>= 2.0 mm` iron/tweezer clearance around every India-DNP THT pad, header, switch, and hand-solderable SMD part so in-house soldering never knocks off nearby JLCPCB-populated 0402/0603 passives.
  - Keep test points accessible with `>= 1.5 mm` probe-tip clearance around tall components.

---

## 3. Footprints, Thermal, Paste & Mask Checklist (Phase 4)

* **Footprint & Pin-1 Audit (KLC + azonenberg):**
  - Confirm every footprint matches the exact ordered MPN package (watch for wide vs. narrow SOIC, QFN exposed-pad dimensions, and top-view vs. bottom-view datasheet pinouts).
  - Verify FPC/FFC connector top-contact vs. bottom-contact orientation.
  - **Mandatory 1:1 Paper Print Gate:** Print the PCB 1:1 on paper at the end of Phase 4 and physically seat Robu.in/Robocraze connectors, switches, modules, and OnlyScrews standoffs on the sheet.
* **Thermal Balance (Anti-Tombstoning):** Use thermal reliefs on plane connections for SMT passive pads (`0402`/`0603`) so both pads reflow at the same temperature; use solid plane connections only for high-current power pads or dedicated heatsinking vias.
* **Solder Paste & Via-in-Pad:**
  - **No uncapped vias in SMD pads** (wicks solder away during reflow).
  - For QFNs / power exposed pads: segment paste stencil aperture into a windowpane grid (`50–70%` coverage) to prevent IC floating/voiding; tent or plug thermal vias on bottom side where appropriate.
  - Zero solder paste apertures on test points or card-edge pads.
* **Solder Mask & Fiducials:**
  - Confirm soldermask apertures exist on all SMT and PTH pads and soldermask dam bridges exist between fine-pitch IC pins.
  - Add **3 asymmetric global fiducials** (1.0 mm copper circle, 2.0 mm mask opening, copper keepout) on the Top layer so pick-and-place machines detect rotated boards.
* **Silkscreen Hygiene:**
  - Text height `>= 0.8 mm`, line width `>= 0.15 mm` (within JLCPCB limits).
  - Zero silkscreen overlapping exposed pads, drills, or dense via fields.
  - Clear **Pin-1 markers** visible *after* parts are soldered (outside component courtyards), diode cathode bars, electrolytic `+` signs, connector pin labels, rail voltage labels on test points, plus **Board Name, Revision (`E0-01`), Date, SKR Tek logo/QR**, and a blank silkscreen box for serial numbers.

---

## 4. KiCad 10 CAM & Blocking Release Verification (Phase 3–5 Gates)

> **Hard Halt Policy:** Every automated script below MUST exit with code `0`. Any non-zero exit code immediately halts phase advancement.

1. **Pre-Route KLC & Critical-Net Lock Gates (Phase 3):**
   - Run `.\scripts\run_klc_gate.ps1` on project custom symbols/footprints (must exit `0`).
   - Apply `templates\*.kicad_dru` to `<project>.kicad_dru`.
   - Lock (`L`) all critical net classes (`Power`, `Buck`/`LX`/`FB`, `Analog`/`RTD`, `USB_90E`, `XTAL`/`RF`) before Freerouting and verify with `python .agents/skills/skr-tek-pcb-workflow/scripts/check_manual_routes.py <board.kicad_pcb>` (exits `1` if any critical net is unlocked/violated; add `--strict` before Phase 4).
2. **Refill Zones + Full DRC with Parity + Sanity Audit (Phases 3, 4, 5):**
   - Run `kicad-cli pcb drc --refill-zones --schematic-parity --severity-all --format json` -> must exit clean (`0` errors, `0` unconnected pads, `0` schematic parity mismatches).
   - Run `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json` -> must exit `0` (`In1.Cu` 0 signal tracks, `B.Cu` active SMD ban, courtyard overlaps, THT clearances, DFT test points, MLCC flex keepout).
   - Run `python .agents/skills/emc/scripts/emc_rules.py --schematic sch.json --pcb pcb.json --config .kicad-happy.json` (Phase 4) -> must exit `0`.
3. **CM-Agnostic & Variant-Locked Exports (`kicad-cli jobset` / CLI into `production_release/`):**
   - `JLCPCB_PCBA` variant (`--no-dnp`): Gerbers (all copper, mask, paste, silk, Edge.Cuts), Excellon PTH/NPTH drill files, IPC-D-356 netlist (`*.d356`), ODB++ (`*_odb.zip`) AND/OR IPC-2581 (`*_ipc2581.xml`), `JLCPCB_CPL.csv`, `JLCPCB_Economy_PCBA_BOM.csv` (with `Alternate_MPN`/`AVL` in `industrial` mode).
   - `FULL_ASSEMBLED` variant: Full BOM, `F.Fab` fabrication + assembly PDFs, 3D PDF, STEP model.
   - `India_DNP` filtered **Interactive HTML BOM (`iBOM`)** + `India_Local_DNP_BOM.csv` (`split_bom_arbitrage.py`).
4. **Blocking Phase 5 Release Gate:**
   - Run `python .agents/skills/kicad/scripts/fab_release_gate.py --schematic sch.json --pcb pcb.json --gerbers gerbers.json --release-dir production_release --config .kicad-happy.json --text` -> must exit `0` (verifies Gerbers + drills, `.d356`, ODB++/IPC-2581, BOM + AVL, 1:1 CPL parity, fab/assembly PDFs).
5. **Visual CAM & CM 3D Preview Sign-Off:** Inspect final Gerbers in KiCad Gerber Viewer, upload Gerbers + BOM + CPL to target CM (e.g., JLCPCB), and visually verify **rotation & Pin-1 polarity** on every IC, diode, LED, polarized cap, and connector before checkout.
