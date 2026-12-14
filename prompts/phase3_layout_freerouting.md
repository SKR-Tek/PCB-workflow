/skr-tek-pcb-workflow

Execute **Phase 3 (Pre-Route KLC QA, Manual Critical Routing & Guardrailed Freerouting CLI)** for `<PROJECT_NAME>`.
1. Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY KiCad command.
2. **Library Gate:** Run `.\scripts\run_klc_gate.ps1` on any custom project symbols/footprints. BLOCK if any error fails.
3. **Apply Stackup DRC Profile:** Copy the selected `templates\*.kicad_dru` into `<PROJECT_NAME>.kicad_dru` before routing.
4. **STRICT AUTOROUTER BAN ON CRITICAL NETS:** NEVER let `freerouting.exe` route buck/switching loops (`LX`, input/output caps, `FB`), crystals, RF feedlines/antennas, precision analog (`RTD`/`ADC`/`AFE`), or differential pairs (`USB_90E`). Build polygons, keepout moats, and lock those critical nets FIRST; verify via `check_manual_routes.py` (non-zero exit blocks progression).
5. **Low-Speed Digital Routing Only:** Route remaining GPIO/I2C/SPI/LED nets via offline `freerouting.exe` (`--gui.enabled=false --feature_flags.offline_mode=true --logging.file.enabled=false --router.autorouter.ignore_net_classes=GND`) with `In1.Cu`/`In2.Cu` declared `(type power)`.
6. **Blocking Gate:** Run `kicad-cli pcb drc --schematic-parity --refill-zones --severity-all` AND `scripts\audit_netlist_sanity.py` (must exit `0`). Export `P3_Layout_Baseline_Report.pdf`, commit, and HARD STOP.
