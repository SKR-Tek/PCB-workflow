# SKR Tek Schematic Drafting Standards & Review Checklists

*Distilled and KiCad-10-adapted from e-con Systems Schematic Drafting Guidelines Rev 0.7, KiCad Library Conventions (KLC), and azonenberg/pcb-checklist (`schematic-checklist.md`). Load during Phase 0 and Phase 2.*

---

## PART 1: KiCad 10 Schematic Drafting Standards (Adapted from e-con Rev 0.7 + KLC)

### 1.1 Sheet Format, Hierarchy & Naming
* **Paper Size (Hard Rule):** **A4 Landscape (`297 x 210 mm`) ONLY** for every sheet. If a circuit gets crowded, split it into a clean hierarchical child sheet—never switch to A3 or Size B.
* **Revision Naming:** Use engineering revisions `E0-01`, `E0-02`, `E1-01` during prototype/bring-up, moving to `R1-00` for production release.
* **Title Block:** Every sheet must display Company (`SKR Tek`), Project Name, Board Name, Sheet Title, Revision, Date, and `Sheet X of Y`. Include a subtle `SKR Tek Confidential` footer note on the left margin.
* **Standard Sheet Sequence (`P<No>_<PAGE_NAME>`):** Adapt to board complexity, keeping this exact logical flow:
  1. `P01_INDEX` (Sheet directory + Revision History table)
  2. `P02_SYSTEM_ARCHITECTURE` (**Root/Page 1 Locked Architecture Block Diagram** + compact key-spec summary table)
  3. `P03_POWER_ARCHITECTURE` (Power tree, voltage/current budget, power-on/off sequence notes)
  4. `P04_CLOCK_RESET_GPIO` (Clock tree, reset topology, firmware-approved GPIO/pin-mux table, important design notes)
  5. `P05_POWER_INPUT` (USB-C / DC jack, reverse polarity, UVLO/OVLO/OCP, TVS, input EMI filter)
  6. `P06_POWER_SWITCHERS_LDOS` (Buck/boost converters, LDOs, 0-ohm isolation jumpers, rail test points)
  7. `P07_MCU_PROCESSOR` (MCU/FPGA, decoupling, crystal, boot straps, SWD/UART debug headers)
  8. `P08_MEMORY_STORAGE` *(if applicable)*
  9. `P09_AFE_SPECIAL_ICS` (Analog front-end, ADCs, op-amps, impedance analyzers, sensors — split into child sheets per functional block)
  10. `P10_CONNECTORS_IO` (External headers, ESD protection, B2B/B2C connectors, shields)
  11. `P11_MISC_MECHANICAL` (Mounting holes, fiducials, mechanical standoffs/OnlyScrews BOM items, stackup diagram)

### 1.2 Architecture Block Diagram Color Standard (Page 1)
* **Green fill:** PCB / Module boundary
* **Red fill / Red arrow:** Power section / Power rails
* **Blue fill:** Processor / MCU / FPGA
* **Purple fill:** Special Function ICs (AFE, ADC, DAC, RF)
* **Grey fill:** Product / Mechanical enclosure boundary
* **Orange dashed box / Dashed black arrow:** DNP / No-Mount components & optional paths
* **Solid black arrow:** Signal paths

### 1.3 Net Naming Conventions (Mandatory)
* **General Signal Syntax:** `<Source_IC>_<Destination_IC>_<Interface_Optional>_<Signal>`
  - Examples: `MCU_ADC_SPI_SCK`, `MCU_AFE_RST`, `USB_MCU_DP`
* **Mandatory Prefixes:**
  - Power rails: `VCC_` using `V` as decimal separator (e.g., `VCC_3V3`, `VCC_1V8`, `VCC_5V0_USB`, `AVCC_3V3`)
  - Crystals: `XTAL_` (e.g., `XTAL_HSE_IN`, `XTAL_HSE_OUT`)
  - Resets: `RST_` (e.g., `RST_MCU_n`, `nRST_SYS`)
  - Clocks: `CLK_` (e.g., `CLK_ADC_24M`)
  - Active-low signals: `n` prefix or KiCad overbar syntax `~{SIGNAL}` (e.g., `nCS_ADC` or `~{CS_ADC}`)
* **Differential Pairs (KiCad Fix — Overrides e-con `_M`):**
  - ALWAYS suffix with **`_P` and `_N`** (or `+` / `-`), e.g., `USB_D_P` / `USB_D_N`, `AFE_IN_P` / `AFE_IN_N`. Never use `_M`, which breaks KiCad's automatic differential pair router.
* **Serial-Path Traceability Suffixes:** Append a suffix whenever a signal passes through a series element so every PCB net stays traceable:
  - Example: `MCU_CLK` -> (series resistor) -> `MCU_CLK_R` -> (level translator) -> `MCU_CLK_LT`
* **Ground Domain Symbols:** Explicitly separate `GND` (digital/main), `GND_ANALOG` (`AGND`), and `GND_EARTH` (chassis/shield). Always copy-paste power/ground symbols rather than retyping net labels to prevent silent single-node typos.

### 1.4 Visual Drafting Hygiene & Color-Coded Notes
* **Grid Discipline (KLC + e-con):** Keep schematic grid snap permanently ON (`50 mil` / `1.27 mm` standard; symbol pins strictly on `100 mil` / `2.54 mm` grid). Never place components or wires off-grid.
* **Pin Exit Rule:** Leave at least **1 grid space** straight out from any component pin before making a 90-degree wire bend.
* **RefDes & Value Alignment:** Keep uniform RefDes/Value placement across all passives and ICs with generous breathing room so annotation never overlaps wires or adjacent components.
* **Explicit Junctions:** Never rely on 4-way wire crossings; use staggered T-junctions with clear junction dots.
* **Hierarchical Pins & Buses:** Use KiCad Hierarchical Labels/Pins with direction set relative to signal source (`Output` -> `Input`, `Bidirectional`). Group parallel data/address lines into buses.
* **Color-Coded Engineering Notes (3 Distinct Colors):**
  - **HW Notes (Blue):** Design intent, formulas, gain calculations, voltage thresholds.
  - **Layout Notes (Teal/Green):** Decoupling distance (`<2 mm`), impedance tags (`DE_90E`, `DE_100E`, `SE_50E`), length matching (`Match within 5 mils`), Kelvin sensing, keepout notes.
  - **SW/Firmware Notes (Orange/Brown):** I2C hex addresses, boot strapping, default GPIO states, register quirks.
* **Strapping & Config Truth Tables:** For any resistor-strapped option (I2C address, boot mode, gain), draw a compact truth table beside the resistors listing `0`/`1` states, marking `DNP` resistors explicitly and boxing the default populated configuration.
* **KiCad Library (KLC) Symbol Check:** No hidden power pins on ICs; all heterogeneous multi-unit symbols must have EVERY unit placed on the schematic; verify pin numbers and thermal-pad nets directly against the datasheet package drawing.

### 1.5 KiCad 10 Variant & BOM Metadata Fields
Every schematic symbol must carry populated fields before Phase 2 exit:
`Reference`, `Value`, `Footprint`, `Datasheet`, `MPN`, `Alternate_MPN` *(mandatory on active/critical parts in `industrial` profile)*, `Manufacturer`, `LCSC_Part`, `JLC_Tier` (`Basic` | `Preferred` | `Extended` | `DNP_India` | `Mech_OnlyScrews`), `Source_Vendor` (`JLCPCB` | `Robu.in` | `Robocraze` | `OnlyScrews`), `DNP` (managed via KiCad 10 variants `JLCPCB_PCBA` and `FULL_ASSEMBLED`).

### 1.6 Blocking Phase 1 & Phase 2 Automated Gates (Halt on Non-Zero Exit)
Before advancing past Phase 1 or Phase 2, execute all applicable gates and **halt immediately on any non-zero exit code**:
- **Phase 1 (Part & Derating Gate):** `python .agents/skills/pcb-part-selection/scripts/part_gate.py --bom-csv <bom.csv> --config .kicad-happy.json` and `python .agents/skills/skr-tek-pcb-workflow/scripts/split_bom_arbitrage.py <bom.csv> --qty <N>`
- **Phase 2 (ERC, BOM & Raw-Netlist Sanity Gate):**
  1. `kicad-cli sch erc --severity-all --format json -o erc.json <root.kicad_sch>` (`Errors: 0`)
  2. `python .agents/skills/pcb-part-selection/scripts/bom_check.py <root.kicad_sch> --config .kicad-happy.json` (stock, local datasheets, MLCC voltage derating, resistor power derating, `Alternate_MPN` / `AVL` check)
  3. `& "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> --config .kicad-happy.json` (orphan R/C nets, missing CS/RST/EN/BOOT pull-ups, diode polarity)

---

## PART 2: Mandatory Phase 2 Schematic Review Checklists

Every item below must be audited per sheet and logged as `PASS`, `FAIL`, or `N/A (Reason)` in `P2_Sheet_<Name>_Report.pdf`.

### 2.1 Electrical Validation Checklist (e-con Sec 5.1 + azonenberg)
- [ ] **ERC Clean:** `kicad-cli sch erc` reports **0 errors**; any unavoidable warning is logged with an explicit engineering justification (zero silent suppressions).
- [ ] **Symbol & Pinout Verification:** Pin numbers, package variant, and thermal-pad net (not always GND!) verified directly against the official datasheet. All units of multi-unit symbols placed.
- [ ] **Net Hygiene:** Zero unintended single-node nets; junctions verified; all signals follow SKR Tek naming (`VCC_`, `XTAL_`, `RST_`, `CLK_`, `n`, `_P`/`_N`).
- [ ] **Passive Derating:**
  - Resistors: Power dissipation (`>= 2x` margin) and tolerance (`1%` for dividers/AFE) verified.
  - Ceramic Caps (MLCC): Voltage rating and **DC-bias capacitance derating (C/V curve)** checked (prefer X7R/X5R/C0G; avoid Y5V).
  - Electrolytic/Tantalum Caps: Polarity, voltage derating (`>= 2x`), and ripple current rating verified.
  - Inductors: RMS current, **saturation current (`Isat` with >=30% headroom)**, DC resistance, and shielding verified.
  - Ferrite Beads / 0-ohm Jumpers / CMCs: Current rating and package power verified (especially at regulator outputs and plane ties).
- [ ] **Power Architecture & Regulators:**
  - Power budget per rail checked against regulator max current and thermal dissipation.
  - Input protection present: fuse/polyfuse, reverse polarity, TVS, UVLO/OVLO/OCP, and inrush check.
  - LDOs and voltage references verified stable with selected output capacitor ESR.
  - Current-sense resistors placed *after* regulator output capacitors (not inside the high-di/dt switching loop).
  - Decoupling caps present on every IC power pin per datasheet + bulk capacitance at PSU entry.
  - Power-on/off sequencing, POR timing, and standby/mixed-domain **back-powering / leakage current** paths checked.
- [ ] **Digital, Clocks & Strapping:**
  - Logic voltage levels matched across domains; bidirectional/interface level translators meet rise/fall timing; no conflicting pull-ups on auto-sensing level translators.
  - Pull-ups present on all open-drain/open-collector pins (I2C, nINT, PG); no duplicate pull-ups/pull-downs on bidirectional lines.
  - Pull-ups/pull-downs connected via resistors (not hard-shorted to rail/GND) for DFT/reworkability unless waived for BOM savings.
  - UART TX/RX, SPI MOSI/MISO, and differential pair polarities verified end-to-end.
  - Series damping/termination resistors placed on clocks and fast-edge signals; AC coupling caps on high-speed transceivers where required.
  - Crystals match IC driver specs with calculated load caps; oscillator jitter/tolerance verified.
  - Boot/POR strap pins have defined power-on states (with truth table on sheet); debug/programming pins default to normal-run mode and are **not power-gated** in sleep mode.
  - Chip manufacturer errata reviewed (e.g., STM32: do not use `JTRST` as normal I/O).
- [ ] **Analog Integrity:**
  - Analog inputs clamped to IC absolute max pin voltage ratings.
  - Op-amp feedback polarity verified (no inverted +/- swaps).
  - Anti-aliasing RC time constants sane relative to ADC sampling rate and input impedance.
  - Analog supply rails (`AVCC`) filtered/isolated from noisy digital rails (`DVDD`).
- [ ] **Unused Pins & DNC:** Unused inputs terminated properly (never floating CMOS inputs); true `DNC` pins marked with `No Connect` and verified unrouted.
- [ ] **DFT, Debug & Connectors:**
  - Test points placed on all power rails, reset, clock, and key debug signals; **0-ohm rail isolation jumpers** included for staged bring-up.
  - Multiple dedicated **GND test points** placed near power and analog probing points.
  - Onboard programming/debug headers (SWD/JTAG/UART) include required voltage reference rails and GND.
  - External power outputs (USB, external sensor ports) have current-limited power switches and ESD protection.
  - B2B/B2C connectors verified for pin current capacity, signal speed rating, **GND guarding**, and mated pin-to-pin orientation (straight-through vs. mirrored).

### 2.2 Component Selection, Safety & EMC Checklist (e-con Sec 5.2)
- [ ] **THT Tail Length:** Through-hole pin lengths compatible with PCB thickness (`1.6 mm` standard).
- [ ] **ESD & Surge:** TVS/ESD diode standoff voltage, clamping voltage, and line capacitance compatible with interface speed (USB, ADC, SPI).
- [ ] **Ground Separation & Shielding:** Single-point connection (`FB` / `0-ohm` / net-tie) defined where AGND/DGND or chassis/shielding separation is required; shield clips and stitching caps provisioned if EMI shielding is planned.
- [ ] **Mounting Holes:** Grounding scheme (isolated vs. chassis-tied via RC/direct) explicitly defined on `P11_MISC_MECHANICAL`.

### 2.3 BOM Optimization & Release Checklist (e-con Sec 5.3 & 5.4 — Mapped to JLCPCB Economy)
- [ ] **Value Consolidation:** Unique passive line items minimized (standardize on common LCSC Basic values: 100 nF, 1 uF, 10 uF, 10 k, 4.7 k, 1 k, 0R) to avoid cascading $3.07 Extended fees.
- [ ] **Vendor & Arbitrage Audit:** Every Extended part justified; all eligible THT/hand-solderable/mechanical parts checked against Robu.in, Robocraze, and OnlyScrews.
- [ ] **Vendor Hardware Checklist Closed:** MCU/IC manufacturer's official hardware design checklist verified closed.
- [ ] **Cross-Team & Mechanical Sync:** Firmware GPIO mapping signed off; heatsink/airflow clearance checked; external switches, LEDs, and connectors accessible in enclosure.
- [ ] **Incremental Annotation Only:** Annotation complete, title blocks updated, zero duplicate RefDes.
