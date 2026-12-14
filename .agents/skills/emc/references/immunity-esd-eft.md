# EMC Immunity, ESD & EFT Protection Rules (TI SZZA009 + ST AN1709)
1. **Strict Port Protection Order:** Route every external interface in exact physical order: `Connector Pad -> TVS/ESD Diode -> Series Limiting Resistor/CMC -> Protected IC Pin`. Zero stub branches exceeding 1.0 mm to the TVS pad.
2. **TVS Return Impedance:** Drop at least 1–2 direct GND vias (`0.3/0.6 mm`) immediately beside the TVS ground pad into `In1.Cu`; never daisy-chain TVS ground through a signal trace.
3. **Current-Injection & Latch-Up Prevention:** Limit fault current into MCU clamping diodes to `< 1 mA` via series resistance; use low-leakage series clamp pairs (`BAT54S` / `BAV199`) rather than leaky Schottky diodes on high-Z dividers.
4. **Slot-Antenna & Loop Control:** Maintain continuous GND stitching vias (<= 10–15 mm spacing on perimeter, <= 3 mm around switching converters and external connectors); never route reset/clock/feedback traces beneath switching inductors.
5. **Unused I/O & Gate Defaults:** Every MOSFET gate driving buzzers/relays/heaters must have a `100 kOhm` pull-down; every SPI `CS_n` must have a `10 kOhm` pull-up; tie unused high-Z inputs cleanly.
