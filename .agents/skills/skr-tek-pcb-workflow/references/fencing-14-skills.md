# Fencing Patch for Your 14 Kept (+1 Optional Fallback) Sub-Skills

Replace ONLY the YAML `description:` frontmatter inside each existing skill folder in `pcb-skills-library/` with the fenced descriptions below so overlapping skills never auto-trigger in the wrong phase.

---

### 1. `datasheets/SKILL.md`
```yaml
---
name: datasheets
description: >-
  Authoritative component datasheet lookup for pinouts, electrical ratings, package drawings,
  and errata. Use across Phases 0-6 whenever verifying specs. Always overrides model memory.
---
```

### 2. `pcb-part-selection/SKILL.md`
```yaml
---
name: pcb-part-selection
description: >-
  Component architecture selection, derating, and trade-off analysis.
  Use ONLY in Phase 1 (Architecture & Cost Lock). Defer pricing, JLCPCB tier priority,
  and Robu/Robocraze/OnlyScrews DNP arbitrage to skr-tek-pcb-workflow.
---
```

### 3. `lcsc/SKILL.md`
```yaml
---
name: lcsc
description: >-
  LCSC component lookup, stock check, and Basic vs. Preferred Extended vs. Extended tier verification.
  Use ONLY in Phases 1, 2, and 5 for JLCPCB PCBA parts. Do NOT use for India-local DNP sourcing.
---
```

### 4. `jlcpcb/SKILL.md`
```yaml
---
name: jlcpcb
description: >-
  JLCPCB Economic PCBA design rules, stackups, DRC limits, Gerber/CPL export, and rotation checks.
  Use ONLY in Phases 1, 3, and 5. Enforce single-sided Top-only Economic PCBA unless Tech Lead overrides.
---
```

### 5. `spice/SKILL.md`
```yaml
---
name: spice
description: >-
  LTspice/ngspice circuit simulation for analog front-ends, filters, op-amp stability, and power rails.
  Use ONLY in Phases 1 and 2 before schematic freeze. Do NOT trigger during PCB layout or CAM release.
---
```

### 6. `pcb-power-supply/SKILL.md`
```yaml
---
name: pcb-power-supply
description: >-
  Buck/boost switcher, LDO, input protection, decoupling, and power-loop engineering.
  Use ONLY in Phases 1, 2, and 3. Do NOT handle battery charging, BMS, or fuel gauges (use pcb-battery-power).
---
```

### 7. `pcb-battery-power/SKILL.md`
```yaml
---
name: pcb-battery-power
description: >-
  Battery charging ICs, BMS, fuel gauges, power-path muxing, and ultra-low-Iq sleep design.
  Use ONLY in Phases 1 and 2 when the board explicitly includes a battery.
  Do NOT trigger on USB-only, wall-adapter, or bench-powered boards.
---
```

### 8. `kicad-new-board/SKILL.md`
```yaml
---
name: kicad-new-board
description: >-
  Initial KiCad 10 project scaffolding and A4 Landscape hierarchical sheet creation.
  Use ONLY in Phase 0 and the start of Phase 2. Do NOT trigger during layout, routing, or board review.
---
```

### 9. `kicad/SKILL.md`
```yaml
---
name: kicad
description: >-
  KiCad 10 CLI commands, jobsets, variant exports, schematic/PCB S-expression edits, and PDF/3D generation.
  Use in Phases 2, 3, and 5 under the direction of skr-tek-pcb-workflow.
---
```

### 10. `bom/SKILL.md`
```yaml
---
name: bom
description: >-
  BOM consolidation, duplicate-value elimination, and variant Split-BOM CSV generation
  (JLCPCB_PCBA vs. India_Local_DNP). Use ONLY in Phases 2 and 5.
---
```

### 11. `kicad-board-review/SKILL.md`
```yaml
---
name: kicad-board-review
description: >-
  Automated KiCad ERC, DRC with schematic-parity, footprint audit, and layout review checks.
  Use ONLY at the Phase 2 ERC gate and Phase 4 post-manual routing audit.
  Do NOT trigger during Phase 1 architecture or Phase 3 initial placement/routing.
---
```

### 12. `emc/SKILL.md`
```yaml
---
name: emc
description: >-
  EMC, return-path continuity, ground partitioning, ESD placement, shielding, and crosstalk audits.
  Use in Phase 3 (stackup/floorplan rules) and Phase 4 (post-manual interactive audit).
---
```

### 13. `pcb-dfc-dfa/SKILL.md`
```yaml
---
name: pcb-dfc-dfa
description: >-
  DFM/DFA checks for JLCPCB Economic PCBA manufacturability, thermal balance, paste/mask,
  and India-DNP hand-solderability/tweezer clearances. Use ONLY in Phases 4 and 5.
---
```

### 14. `pcb-bringup-debug/SKILL.md`
```yaml
---
name: pcb-bringup-debug
description: >-
  Post-fabrication hardware smoke testing, rail-by-rail bring-up, probing checklists, and ECO logging.
  Use STRICTLY in Phase 6 after PCBs arrive. Do NOT trigger during design phases 0-5.
---
```

### 15. `digikey/SKILL.md` *(Optional Fallback Only)*
```yaml
---
name: digikey
description: >-
  Parametric IC discovery fallback ONLY when LCSC parametric filters fail in Phase 1.
  NEVER use DigiKey for purchasing, pricing, or BOM sourcing.
---
```
