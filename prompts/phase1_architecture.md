/skr-tek-pcb-workflow

Start **Phase 1 (System Architecture, Power Budget, Pin-Mux & Part Selection)** for `<PROJECT_NAME>` in a fresh session.
Follow `docs/HARDENED_RULES.md` and `.agents/skills/pcb-part-selection/references/derating-commercial-industrial.md`:
1. Define system block diagram, power tree (input protection, buck/LDO thermal math inside enclosure, battery failover, sleep current budget), and full MCU pin-mux table (zero conflicts with internal Flash/PSRAM, strapping pins, or Wi-Fi/ADC2).
2. Select JLCPCB Economic Top-Side SMD parts prioritizing Basic/Preferred tiers (paid Extended <= 7); route THT, bulky connectors, and mechanicals to the India local DNP BOM.
3. Enforce Industrial/Commercial component derating (MLCC voltage <= 50% DC bias, resistor power <= 50%, MOSFET Vds <= 70%) and verify every critical IC/diode/switch pinout from datasheets.
4. Generate `P1_Architecture_Spec.pdf` + initial BOM table, commit, and HARD STOP for Tech Lead sign-off before Phase 2.
