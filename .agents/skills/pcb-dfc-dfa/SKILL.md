---
name: pcb-dfc-dfa
description: >-
  DFM/DFA checks for JLCPCB Economic PCBA manufacturability, thermal balance, paste/mask,
  and India-DNP hand-solderability/tweezer clearances. Use ONLY in Phases 4 and 5.
---

# PCB DFC / DFM / DFA Checklist

## 1. Phase 1: BOM Consolidation & Part Selection (Cost Drivers)
- **Consolidate unique BOM lines**: Reuse required precision values for non-critical nets (e.g., use an existing 12k 1% resistor for generic pull-ups/strapping instead of adding a 10k 5% line) to cut feeder setups, reel changes, and sourcing overhead.
- **Standardize passive packages**: Use `0603` (or `0805`) across the board where space allows—no surcharge, easy hand-rework, and resistor values are printed on the body (unlike `0402`/`0201`).
- **Avoid JLCPCB Extended feeder adders early**: Prefer JLCPCB **Basic** parts ($0 feeder fee in Economic PCBA) over **Extended** parts (~$3/unique part feeder fee); Extended fees dominate low-volume/prototype BOMs.
- **Stay within Economic PCBA limits** `[VERIFY VISUAL]`: Economic caps at 6 layers, `0402` min passives, and `0.5 mm` min BGA pitch; using `0201` or `0.3–0.4 mm` pitch BGAs forces Standard PCBA and X-ray inspection.
- **Prefer inspectable packages**: Choose QFP over QFN/BGA when design permits; BGAs require X-ray inspection and tighter routing rules.
- **Approve non-critical substitutes**: Qualify lower-cost generic passives (e.g., 5% `0603` 10k) for non-critical paths at volume.

## 2. Fabrication Cost Drivers (Layer Count, Size, Features, Process)
| Driver | Cost-Effective Baseline | Avoid Unless Required (Cost Adder) |
| :--- | :--- | :--- |
| **Layer count** | 4-layer (outer signal, inner solid GND/PWR) | 6+ layers (use only for BGA fanout or controlled impedance) |
| **Board size** | Compact, <=100x100 mm `[VERIFY VISUAL]` | Oversize outlines (e.g., 100x150 mm jumps unit price) `[VERIFY VISUAL]` |
| **Via / trace** | `0.7 mm` pad / `0.3 mm` hole; `0.3 mm` sig, `>=0.5 mm` pwr | Fab minimums (e.g., `0.1 mm` trace) outside BGA/QFN escapes |
| **Via tech** | Standard through-hole vias | HDI (blind/buried/microvias), epoxy-filled/capped (unless included) |
| **Stackup / mat** | Standard FR4, `1.6 mm`, `1 oz` copper, no impedance req | Custom stackups `[VERIFY VISUAL]`, controlled impedance, heavy copper, `0.8 mm` |
| **Finish / mask** | HASL or OSP; green solder mask | ENIG (only for BGA flatness), non-green mask (needs wider webs, longer lead) |
| **Board extras** | Standard routed outline | Gold fingers, edge plating, castellated holes, bottom silkscreen |

- **Favor spacing over trace width**: In wet etching (`etch comp`), tight spacing is harder to manufacture than narrow traces—maximize copper-to-copper spacing.
- **Widen after escape**: Restrict minimum trace/space rules locally to BGA/QFN escapes, then widen traces immediately outside to improve yield.
- **Let the fab panelize**: Do not pre-panelize unless required; if building an array, add assembly railings, prevent overhanging parts, and balance V-score vs. routing.
- **Specify finished holes**: Call out finished hole size + tolerance (`+/-3 mil` plated, `+/-2 mil` NPTH); let the fab size the drill for plating/HASL and remove non-functional pads to reduce drill deflection.

## 3. Phase 3: Stencil, Reflow & Placement DFA
- **Pads & solder mask**: Use rounded corners on SMD pads for cleaner paste release and wet etching. Maintain `>=4 mil` solder mask web between fine-pitch pads; leave mask 1:1 with pad unless marking a "do not touch" zone.
- **QFN thermal-pad window-paning**: Segment large QFN exposed-pad paste apertures into a window-pane grid (50–70% coverage) to prevent outgassing voids and component floating during reflow.
- **Acid traps**: Avoid acute trace-to-pad angles; enable teardrops (or add fab note `OK to add teardrops`).
- **Single-sided assembly**: Place all SMD parts on one side when possible; never do two-sided THT. If mixed double-sided, put BGAs, THT, and heavy/hot parts on top, light chip passives on bottom (avoids gluing heavy bottom parts).
- **BGA & edge clearances**: Never place BGAs back-to-back on opposite sides (blocks X-ray). Keep `>=5 mm` between BGAs and passives for rework/reballing, and keep THT away from BGAs. Keep parts `>=2 mm` from board edge (stripline) or `>=4 mm` (non-stripline) `[VERIFY VISUAL]`, and keep heavy/BGA parts away from edges.
- **Thermal shadowing & weight**: Distribute heavy parts evenly to avoid board bow. Do not place tiny chip passives directly next to tall/large components (thermal shadow causes weak/open joints) `[VERIFY VISUAL]`. Leave tool-free clearance around press-fit connectors.
- **Polarity & orientation**: Use explicit polarity symbols (`+`/`A` anode, `K`/`C` cathode) on silkscreen—polarity errors are the #1 DFA defect. Keep `0°` footprint orientation consistent with reel feed direction.
- **THT vs. SMD separation**: Eliminate or minimize THT to avoid wave/manual soldering; group and space THT away from fine-pitch SMD/BGAs.

## 4. Phase 4: Pre-Order Release Gate Checklist
- [ ] **Fab drawing (PDF + Gerber layer)** included with notes: finished hole tolerances, stackup/impedance (or `no requirement`), `OK to add teardrops`, `OK to remove non-functional pads`, mask no-touch zones, and fab logo/date-code keep-out.
- [ ] **Copper balance**: Inner/outer layers balanced with copper pours (fab adds thieving on sheet) to prevent warp/delamination.
- [ ] **Silkscreen & polarity**: Reference designators legible and clear of pads (not clipped by fab); all polarized parts marked `+`/`A`/`K`.
- [ ] **Fiducials**: 4 board fiducials placed—3 round + 1 square for unambiguous orientation.
- [ ] **Data package**: Export **IPC-2581** or **ODB++** (required for flying probe and pick-and-place), or Gerbers for fab + ODB++ for assembly; request fab-edited Gerbers back for approval on RF/controlled-impedance nets.

---
<!-- SKR-TEK-PHASE-FENCE -->
## SKR Tek Phase Fence
- **Scope:** Phase 4 ONLY. Check JLCPCB Economic DFM/DFA rules, clearances, silkscreen, and CPL rotation offsets.

- **Mandatory v2.1 Reference:** Read `references/dft-pogo-checklist.md` before executing this phase.

