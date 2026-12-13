/skr-tek-pcb-workflow

Execute **Phase 3 (4-Layer Geometry Guardrails + 2-Pass Local Freerouting CLI + Physics Audit)** for `<PROJECT_NAME>`.
Follow `docs/HARDENED_RULES.md`:
- Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY KiCad command.
- NEVER write a custom Python autorouter. Use local `freerouting.exe` (`--gui.enabled=false --feature_flags.offline_mode=true --logging.file.enabled=false --router.autorouter.ignore_net_classes=GND`).
- Enforce 4-layer `JLC04161H-7628`: `In1.Cu` unbroken solid GND (`0` signal tracks), `In2.Cu` power pours, Buck hot-loop polygons + inductor under-keepout, Analog Quiet Zone keepout perimeter during Pass 2, and RF antenna all-layer keepout.
- Close all DRC errors and unconnected items (`0 errors`, `0 parity`, `0 unconnected`, `0 track_dangling`), run `scripts/audit_netlist_sanity.py`, unlock all tracks (`locked = false`), export `P3_Layout_Baseline_Report.pdf`, commit, and HARD STOP for human inspection.
