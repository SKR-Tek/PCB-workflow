# Hardened SKR Tek PCB Rules

1. **Fresh Sessions & Sandbox Isolation:** Start a fresh session per phase and dot-source `. .\scripts\set_kicad_env.ps1` before every `kicad-cli` or KiCad `python.exe` command.
2. **Routing Rules:** Never write a custom Python trace router. Use local `freerouting.exe` CLI with `In1.Cu` and `In2.Cu` set to `(type power)` and `--router.autorouter.ignore_net_classes=GND` so signal routing stays on `F.Cu` and `B.Cu`.
3. **Raw Netlist Sanity:** Run `scripts/audit_netlist_sanity.py` after PCB sync and before CAM release to catch missing schematic junctions (orphan R/C nets), reversed diodes, `In1.Cu` tracks, and `B.Cu` SMDs.
4. **Analog & Power Integrity:** Keep `In1.Cu` as an unbroken ground plane, place analog filter caps on the IC side of series input resistors, avoid `< 5 nA` leakage offenders on precision analog lines, and keep paid JLCPCB Extended parts to 7 or fewer with India local DNP arbitrage.
5. **Pre-Payment Check:** Visually inspect `CPL_JLCPCB.csv` inside JLCPCB's 3D Assembly Preview before paying.
