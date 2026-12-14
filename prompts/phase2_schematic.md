/skr-tek-pcb-workflow

Phase 1 is APPROVED. Start **Phase 2 (Hierarchical Schematic Capture, ERC = 0 & Raw-Netlist Sanity Gate)** for `<PROJECT_NAME>` in a fresh session.
Follow `docs/HARDENED_RULES.md`:
1. Dot-source `. .\scripts\set_kicad_env.ps1` before EVERY `kicad-cli` or KiCad `python.exe` command.
2. Build clean hierarchical KiCad 10 sheets with explicit junctions (never rely on visual wire crossings), `10 kOhm` pull-ups on every SPI `CS_n`, `100 kOhm` pull-downs on every MOSFET alarm/relay gate, and analog filter caps on the IC side of series input resistors.
3. Verify `kicad-cli sch erc --severity-all --format json` returns **0 errors** and **0 footprint link issues**.
4. Sync initial `.kicad_pcb` (`JLC04161H-7628` 4-layer stackup), run `scripts/audit_netlist_sanity.py` + `scripts/split_bom_arbitrage.py`, export Phase 2 schematic review PDFs, commit, and HARD STOP before Phase 3.
