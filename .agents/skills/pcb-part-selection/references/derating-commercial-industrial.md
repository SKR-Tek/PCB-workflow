# Component Derating Table (Commercial vs. Industrial Profiles)

Use **Industrial (Default for SKR Tek field hardware)** unless explicitly downgraded to Prototype/Commercial.

| Component Type | Stress Parameter | Commercial (80%) | Industrial (Default) | Practical Design Rule |
| :--- | :--- | :---: | :---: | :--- |
| **MLCC Capacitors (X7R/X5R)** | Applied DC Voltage | <= 70% $V_R$ | **<= 50% $V_R$** | Use >= 10 V (prefer 16 V/25 V) on 3.3 V & 5 V rails to avoid DC-bias capacitance collapse. |
| **Electrolytic / Tantalum** | Applied DC Voltage | <= 75% $V_R$ | **<= 50% $V_R$** | Never run tantalum near rated voltage; prefer MLCC or derated polymer. |
| **Chip Resistors (0603/0805)** | Power Dissipation | <= 70% $P_R$ | **<= 50% $P_R$** | For 0603 (100 mW rated), keep steady dissipation <= 50 mW. |
| **MOSFETs (`AO3400A`/`AO3401A`)** | $V_{DS}$ / $I_D$ / $T_J$ | <= 80% / <= 75% | **<= 70% $V_{DS}$ / <= 60% $I_D$** | Check $R_{DS(on)}$ at actual worst-case $V_{GS}$ (not 10 V datasheet headline). |
| **Diodes / Schottky / TVS** | Reverse Voltage & Current | <= 80% | **<= 70% $I_F$** | Pick TVS $V_{RWM}$ >= 1.1x max adapter voltage (e.g., `SMBJ6.5CA` for 5 V nominal, not `SMBJ5.0A`). |
| **Inductors (Buck)** | Peak Current ($I_{sat}$) | <= 80% $I_{sat}$ | **<= 70% $I_{sat}$** | Verify $I_{sat}$ > peak switch current at hot ambient inside sealed enclosure. |
| **Linear Regulators / Chargers** | Junction Temp ($T_J$) | <= 115 C | **<= 100 C** | Compute $T_J = T_{amb,box} + P_D \cdot R_{\theta JA}$; use synchronous buck instead of SOT-23 LDO above ~250 mW inside IP65 enclosures. |
