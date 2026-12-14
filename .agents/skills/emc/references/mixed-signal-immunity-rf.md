# Mixed-Signal, Immunity & RF/Crystal Layout Checklist

## 1. Mixed-Signal Grounding (ADI MT-031)
- Default to a **single unbroken solid GND plane (`In1.Cu`)**; partition component placement by quiet analog vs. noisy switching/RF zones instead of slicing the ground plane.
- Tie IC `AGND` and `DGND` pins together locally at the shortest possible path to the unified GND plane (prevents >300 mV ground bounce and latch-up).
- Isolate analog supplies (`AVCC`) with an RC or ferrite-bead filter placed directly at the analog quiet-zone entry, never routing digital return currents through the analog corner.
- Place differential EMI filter capacitors on the **IC pin side** of series input resistors (never on the connector side).

## 2. EMI & Immunity / Susceptibility (TI SZZA009 & ST AN1709)
- Avoid slot antennas: never cross signal traces over plane splits or dense via curtains that sever `In1.Cu` return paths.
- Place ESD protection diodes **strictly inline** at external ports (USB, reed switches, external buttons, sensor headers) with the shortest possible GND via return.
- Never place high-leakage ESD arrays (`SRV05-4`, up to 5 uA) on precision high-impedance/RTD analog inputs; use `< 5 nA` low-leakage clamps (`BAV199`) or leave DNP if internal clamping suffices.
- Limit current injection into MCU I/Os during faults (series resistor + low-leakage rail clamp `BAT54S` / `BAV199`, avoiding hot Schottky reverse leakage on high-Z dividers).
- Terminate or tie unused high-impedance inputs cleanly; keep high-current switching loops (buck `LX` + input/output caps) minimal and away from feedback/reset traces.

## 3. RF Modules & Crystals (Espressif Hardware Design Guidelines)
- **PCB Antenna:** Place at board edge or overhanging with a **full all-layer copper/via/component keepout** underneath and beside the antenna, and target >= 15 mm clearance from metal housing parts, batteries, and screws.
- **RF Feedlines (bare-chip):** Outer layer only, consistent 50-ohm width, zero vias, 135-deg bends or arcs, unbroken adjacent GND plane, dense GND stitching vias along both sides.
- **Crystals:** Keep >= 2.0 mm clearance from noisy pins/magnetic inductors, **zero vias** on clock traces, zero signal traces routed under the crystal, load caps grounded next to crystal GND, surrounded by ground copper + stitching vias.
