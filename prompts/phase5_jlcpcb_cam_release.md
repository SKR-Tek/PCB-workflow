/skr-tek-pcb-workflow

Phase 4 is APPROVED. Execute **Phase 5 (JLCPCB Economic PCBA + India DNP CAM Release)** inside `/production_jlcpcb/` for `<PROJECT_NAME>`.
- Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY KiCad command.
- Re-verify `DRC = 0`, `0 parity`, `0 unconnected`, `0 dangling`.
- Export 4-layer Gerbers + Excellon PTH/NPTH drills -> `<PROJECT_NAME>_Gerbers.zip`.
- Export Top-only SMD `BOM_JLCPCB.csv` (paid Extended <= 7) + rotation-verified `CPL_JLCPCB.csv` (exact 1-to-1 designator parity).
- Run `scripts/split_bom_arbitrage.py` -> `India_Local_DNP_BOM.csv` & `Arbitrage_Summary.md`.
- Export `P5_Assembly_FFab.pdf` + `P5_Fab_Release_Report.pdf`, commit & tag release, and HARD STOP for mandatory JLCPCB 3D Assembly Preview verification before checkout.
