/skr-tek-pcb-workflow

Execute **Phase 4 (Independent DRC, EMC, Mechanical, DFM/DFA & CPL Pre-Check)** for `<PROJECT_NAME>`.
- Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY KiCad command.
- Run `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all --format json` -> confirm `0` errors, `0` parity, `0` unconnected, `0` dangling tracks.
- Run `scripts/audit_netlist_sanity.py` and `scripts/check_manual_routes.py`; verify zero orphan R/C nets, correct diode/FET polarity, `>= 1.5 mm` THT body clearances, `>= 3.25 mm` M3 standoff clearance, clean silkscreen, and adequate thermal vias under heat-dissipating EPADs.
- Generate `P4_Audit_Report.pdf` with a verified CPL rotation pre-check table, commit, and HARD STOP for sign-off.
