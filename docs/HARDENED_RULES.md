# Hardened SKR Tek PCB Rules

1. **Fresh Sessions & Sandbox Isolation:** Start a fresh session per phase and dot-source `. .\scripts\set_kicad_env.ps1` before every `kicad-cli` or KiCad `python.exe` command.
2. **Routing Rules:** Never write a custom Python trace router. Use local `freerouting.exe` CLI with `In1.Cu` and `In2.Cu` set to `(type power)` and `--router.autorouter.ignore_net_classes=GND` so signal routing stays on `F.Cu` and `B.Cu`.
3. **Raw Netlist Sanity:** Run `scripts/audit_netlist_sanity.py` after PCB sync and before CAM release to catch missing schematic junctions (orphan R/C nets), reversed diodes, `In1.Cu` tracks, and `B.Cu` SMDs.
4. **Analog & Power Integrity:** Keep `In1.Cu` as an unbroken ground plane, place analog filter caps on the IC side of series input resistors, avoid `< 5 nA` leakage offenders on precision analog lines, and keep paid JLCPCB Extended parts to 7 or fewer with India local DNP arbitrage.
5. **Pre-Payment Check:** Visually inspect `CPL_JLCPCB.csv` inside JLCPCB's 3D Assembly Preview before paying.

## v2.1 Additions (Lean Production Guardrails — 16 Skills Preserved)
- **Complete Phase Prompts:** Use `prompts/phase1_architecture.md` through `prompts/phase5_release.md` in fresh sessions at every phase gate.
- **Distilled Engineering References (Auto-loaded inside existing skills):**
  - `.agents/skills/emc/references/mixed-signal-grounding.md`, `immunity-esd-eft.md`, and `rf-wireless-crystal.md` (ADI MT-031 + TI SZZA009/ST AN1709 + Espressif RF/crystal rules)
  - `.agents/skills/pcb-part-selection/references/derating-commercial-industrial.md` (Commercial/Industrial component derating table)
  - `.agents/skills/pcb-dfc-dfa/references/dft-pogo-checklist.md` (Single-side pogo test-point DFT + custom-part KLC QA)
- **Automated Courtyard & Pull-Up Gate:** Run `scripts/audit_netlist_sanity.py` (v2.1) at Phase 2->3 and Phase 4 to catch courtyard overlaps, tight THT clearances (`< 0.50 mm`), orphan R/C nets, missing CS/EN/BOOT pull-ups, and inverted diodes.
