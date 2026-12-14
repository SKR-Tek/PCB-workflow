# RF, Wireless Module & Crystal Layout Rules (Espressif / General RF)
1. **PCB / Chip Antenna Keepout:** Place antenna at board edge or overhanging; enforce a **full all-layer copper, pour, via, and component keepout** beneath and around the antenna clearance zone.
2. **Mechanical Detuning Margin:** Maintain >= 15 mm clearance from batteries, metal enclosures, LCD/OLED frames, and metal screws to the antenna radiating element.
3. **50-Ohm RF Feedlines (Bare IC):** Route strictly on outer layer with impedance-calculated width, zero vias, smooth curves or 135-deg bends, unbroken `In1.Cu` ground reference, and dual rows of GND guard vias along both edges.
4. **Crystal & Oscillator Isolation:** Keep crystals >= 2.0 mm away from switching nodes/inductors, **zero vias** on XTAL traces, zero signals routed underneath the crystal body, load capacitors grounded directly to the crystal GND pin, and guard-ring stitched to `In1.Cu`.
5. **RF Power Integrity:** Place 10 uF + 100 nF decoupling at the RF module VDD pin with >= 0.50 mm (20 mil) power feeds and full thermal/GND via array under the module EPAD.
