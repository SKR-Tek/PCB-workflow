# SKR Tek PCB Workflow — Hardened Rules (v2.0)

## 1. Session, Sandbox & Quota Hygiene
- Always start a **fresh AI agent session** at every Phase Gate (Phase 0/1 -> 2 -> 3 -> 4 -> 5).
- Keep non-PCB skills (Blender, video/Reels) out of global `~/.agents/skills` and `~/.gemini/skills`.
- Before EVERY `kicad-cli` or KiCad `python.exe` command, dot-source `. .\scripts\set_kicad_env.ps1`.

## 2. Routing Architecture (No Python Autorouters)
- **PERMANENT BAN:** Never write or debug a custom Python trace autorouter (`route_p3_pcb.py` etc.).
- Use `pcbnew` Python strictly for placement, 4-layer stackup (`JLC04161H-7628`), copper polygons, rule-area keepouts, GND/power fanout vias, DSN/SES exchange, and targeted stub cleanup.
- Use local **Freerouting CLI** headlessly for trace routing:
  `freerouting.exe --gui.enabled=false --feature_flags.offline_mode=true --logging.file.enabled=false --router.autorouter.ignore_net_classes=GND -de board.dsn -do board.ses`
- Declare `In1.Cu` (solid unbroken GND) and `In2.Cu` (power pours) as `(type power)` in `.dsn` so Freerouting routes signals strictly on `F.Cu` and `B.Cu`.

## 3. Mandatory Raw-Netlist Verification Gate (Never Trust ERC=0 / DRC=0 Alone)
Run `scripts/audit_netlist_sanity.py` after Phase 2 sync and Phase 4 cleanup to verify:
1. **Zero missing schematic junctions:** Inspect every 2-pin `Net-(R*/C*-Pad*)` orphan net (e.g., verify `EN` and `BOOT` RC networks actually connect to MCU pins).
2. **Diode & Power-Path polarity:** Verify every flyback diode has Cathode on `+V` and Anode on switch drain; prefer P-FET reverse-polarity (`AO3401A`) + bidirectional TVS (`SMBJ6.5CA`) over series Schottky drops; verify low-leakage rail clamps (`BAT54S` / `BAV199`) on sense dividers.
3. **Analog Front-End:** Place differential filter caps on the **IC side** of series input resistors; enforce `< 5 nA` ESD leakage (never `SRV05-4` on precision RTD/ADC inputs).
4. **SPI & Reset Hygiene:** Every SPI slave (`CS_n`) has a `10 kΩ` pull-up; every FET buzzer/relay gate has a `100 kΩ` pull-down; every 4-pin tactile switch pairs `1-2` and `3-4` cleanly with F.Cu bridges.
5. **Mechanical & Thermal:** `>= 1.5 mm` body clearance around THT buzzers/headers/connectors, `>= 3.25 mm` standoff radius around M3 mounting holes, 4-6+ thermal vias under linear chargers (`TP4056`) and RF modules, and `0` dangling tracks.

## 4. Phase 5 Manufacturing & Cost Arbitrage
- Run `scripts/split_bom_arbitrage.py` (JLCPCB Economic Top-Side SMD Basic/Preferred priority, paid Extended <= 7, THT/mech routed to India local DNP BOM).
- **Mandatory pre-payment gate:** Upload Gerbers + `BOM_JLCPCB.csv` + `CPL_JLCPCB.csv` to JLCPCB's **3D Assembly Preview** and visually verify Pin-1 / cathode / USB-C centroid alignment before checkout.
