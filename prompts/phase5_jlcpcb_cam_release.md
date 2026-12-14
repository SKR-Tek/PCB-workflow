/skr-tek-pcb-workflow

Phase 4 is APPROVED. Execute **Phase 5 (CM-Agnostic Production CAM & Assembly Release)** for `<PROJECT_NAME>`.
1. Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY KiCad command.
2. Re-run `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all` and `scripts\audit_netlist_sanity.py` (both must pass with exit code `0`).
3. Export **CM-agnostic fabrication data** into `/production_release/`:
   - **Gerbers + Excellon PTH/NPTH drills** (`gerbers/` + `<PROJECT_NAME>_Gerbers.zip`).
   - **IPC-D-356 Netlist** (mandatory bare-board electrical test reference):
     `kicad-cli pcb export ipcd356 --output production_release\<PROJECT_NAME>.d356 <PROJECT_NAME>.kicad_pcb`
   - **ODB++ AND IPC-2581** (universal single-package CM handoff):
     `kicad-cli pcb export odb --precision 6 --compression zip --units mm -o production_release\<PROJECT_NAME>_odb.zip <PROJECT_NAME>.kicad_pcb`
     `kicad-cli pcb export ipc2581 --output production_release\<PROJECT_NAME>_ipc2581.xml <PROJECT_NAME>.kicad_pcb`
4. Export BOM (with AVL primary + drop-in alternate MPNs), rotation-verified CPL, India DNP split (`split_bom_arbitrage.py`), and `F.Fab` assembly + fab drawings (including IPC-6012 Class 2/3 & stackup notes).
5. Run `fab_release_gate.py` (must exit `0`), compile `P5_Fab_Release_Report.pdf`, commit & tag release, and HARD STOP for mandatory CM 3D Assembly Preview check.
