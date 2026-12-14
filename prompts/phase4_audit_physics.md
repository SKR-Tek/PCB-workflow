/skr-tek-pcb-workflow

Execute **Phase 4 (Blocking DRC, EMC/Immunity/RF, DFT, Mechanical & CPL Audit)** for `<PROJECT_NAME>`.
1. Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY KiCad command.
2. Read active profile from the unified review config and run ALL blocking checks (any non-zero exit code halts Phase 4):
   - `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json` (`0` errors, `0` parity, `0` unconnected, `0` dangling tracks).
   - `scripts\audit_netlist_sanity.py` (orphan R/C nets, diode polarity, `In1.Cu` tracks, `B.Cu` active SMDs, courtyard overlaps, THT clearances, DFT test-point coverage, MLCC mounting-hole flex stress).
   - `emc\scripts\emc_rules.py` (referencing `mixed-signal-grounding.md`, `immunity-esd-eft.md`, and `rf-wireless-crystal.md`).
   - `pcb-part-selection\scripts\part_gate.py` (voltage/power/DC-bias derating + AVL second-source check).
3. Audit every polarized/multi-pin SMD footprint against target CM CPL orientation offsets.
4. Export `P4_Audit_Report.pdf`, commit, and HARD STOP for Tech Lead sign-off.
