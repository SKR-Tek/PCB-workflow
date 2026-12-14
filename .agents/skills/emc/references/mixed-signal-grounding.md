# Mixed-Signal Grounding & Precision AFE Rules (ADI MT-031)
1. **Unified Solid Ground Plane:** Default to a single unbroken `In1.Cu` GND plane; isolate analog vs. digital via floorplanning zones, never by cutting slots under SPI/I2C/clock traces.
2. **Local AGND/DGND Tie:** Tie mixed-signal IC `AGND` and `DGND` pins together at the lowest-inductance path directly under/beside the IC so ground-bounce never exceeds 300 mV.
3. **Analog Supply Entry:** Filter `AVCC` with a series RC or ferrite bead + local 100 nF + 10 uF decoupling at the quiet-zone boundary; never place switching converters or bulk return paths inside the analog quadrant.
4. **Differential Filter Order:** Always place differential EMI filter caps on the **IC pin side** of series input resistors (Connector -> Series R -> Diff Cap -> IC Pins).
5. **Leakage Floor:** Keep ESD/clamp diode leakage `< 5 nA` on high-impedance ADC/RTD inputs (`BAV199`, never `SRV05-4` on PT100/precision sense lines).
