# Lite DFT, Pogo-Pin Accessibility & Custom Footprint QA

## 1. Test Points & Pogo-Pin DFT (Sierra Circuits Lite)
- Place all bring-up and production test pads (`TP*`) on **one accessible side** (`F.Cu` or `B.Cu` consistently for test-jig pogo contact).
- Pad diameter: **>= 1.2 mm** (standardize on **1.5 mm** for bench probing and pogo jigs); center-to-center pitch **>= 2.54 mm** where pogo pins land.
- Minimum test-pad clearance: >= 1.5 mm from tall THT parts (`BZ1`, headers, electrolytic caps) and >= 2.0 mm from board edge.
- Mandatory test nets: Input power, regulated rails (`VCC_3V3`, `AVCC_3V3`), `VBAT`, `GND_PWR`, `GND_ANA`, `EN`/reset, `BOOT`, and debug `UART`/`SWD`.

## 2. Custom Footprint & Symbol QA (KLC Gate — Custom Parts Only)
- Official KiCad 10 standard libraries are pre-vetted; apply strict checks whenever creating or importing **custom** symbols/footprints (switches, connectors, modules):
  - Zero hidden power pins; verify every pin electrical type so ERC catches floating nets.
  - Verify courtyard (`F.CrtYd`) completely encloses physical body + pads with >= 0.25 mm margin.
  - Verify silkscreen-to-pad clearance >= 0.20 mm and unambiguous Pin-1 / Cathode marking outside the component body.
  - Cross-check internally paired switch pins (e.g., `TS-1187A` 1-2 & 3-4) against the physical datasheet before routing.
