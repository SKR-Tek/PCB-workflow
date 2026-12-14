---
name: pcb-bringup-debug
description: >-
  Post-fabrication hardware smoke testing, rail-by-rail bring-up, probing checklists, and ECO logging.
  Use STRICTLY in Phase 6 after PCBs arrive. Do NOT trigger during design phases 0-5.
---

# PCB Bring-Up & Hardware Debug Checklist

**Core Rule**: *Nothing gets power until all unpowered checks pass.* Plan for >1 board spin.

## 1. Pre-Power Setup & ESD Discipline
- **Label & log**: Assign a unique ID/serial to every bare/assembled board and open a dedicated bring-up log before touching probes.
- **ESD handling**: Treat every board as ESD-sensitive (wrist strap, grounded mat); a static zap creates latent defects that fail later.
- **Verify test access**: Confirm test points, debug headers (JTAG/SWD/UART), and boot-mode jumpers/DIP switches are accessible; set boot-mode pins to debug/JTAG mode (e.g., cascade mode) before power-up.

## 2. Visual / Microscope Pre-Power Inspection
- Inspect the entire assembled board under a microscope before applying power:
  - **Solder joints**: Check fine-pitch ICs (QFN/QFP/connectors) for solder bridges, opens, or tombstoned passives.
  - **Polarity & orientation**: Verify Pin 1 alignment on all ICs/connectors and polarity on diodes, LEDs, and tantalum/electrolytic caps.
  - **Assembly defects**: Check for missing, shifted, or wrong-value components and leftover solder balls/flux debris.

## 3. Unpowered Rail-to-GND Checks
- Measure **every** power rail to GND with a multimeter (resistance and diode mode) before connecting a supply:
  - Record baseline rail-to-GND resistance in the bring-up log.
  - **Hard stop**: A dead short (near `0 Ω`) on any rail is a stop sign—do **not** apply power until the short is isolated and cleared.

## 4. Current-Limited Bench PSU Staging
- Connect a **current-limited lab bench power supply** (never an unlimited wall adapter on first power-up).
- Set a conservative current limit sized to expected idle draw, then **ramp voltage slowly** while watching the current readout to catch hidden shorts or excess quiescent current before damage occurs.
- If Power-Good (`PG`) / power-sequencing LEDs exist, confirm they illuminate in the expected sequence.

## 5. Power-Rail, Sequencing & Clock Checks
- **Probe all rails**: Measure every regulated rail directly at its output capacitors (e.g., `3.3 V`, `1.8 V`, `1.35 V`, `1.0 V`) `[VERIFY VISUAL]`.
- **Check ripple & spec**: Verify DC voltage and AC ripple fall within every downstream IC's datasheet limits—out-of-spec rails or excessive ripple cause immediate damage or reduced lifespan.
- **Verify clocks & reset**: Probe all crystals and CMOS oscillators (e.g., `33.33 MHz` system clock) and reset lines using a scope with sufficient bandwidth (low-bandwidth USB scopes will miss/attenuate high-frequency clocks). Confirm clock frequency and amplitude before attempting digital debug.

## 6. Shorted-Rail Fault-Isolation Workflow
If a rail reads `~0 Ω` unpowered or trips the bench PSU current limit:
1. **Cut power immediately** and re-inspect the affected rail's IC pins, decoupling caps, and connectors under the microscope for bridges or reversed polarity.
2. **Isolate subcircuits**: Open series ferrite beads, `0 Ω` jumpers, or regulator output inductors to split the rail into source vs. load segments.
3. **Narrow the fault**: Re-measure resistance to GND on each isolated segment; check suspect decoupling capacitors and power ICs on the shorted side.
4. **Verify cleared**: Re-confirm healthy rail-to-GND resistance before re-applying current-limited bench power.

## 7. Incremental Block Bring-Up & Rev B Logging
Bring up **one hardware block at a time**—do not debug peripherals until the base system is proven:
1. **Power & Clocks**: All rails in spec, PG asserted, oscillators/resets verified.
2. **Debug Interface**: Confirm JTAG/SWD scan chain detects target IDs and can read/write on-chip memory/registers.
3. **Minimal Bring-Up Image**: Flash a minimal test (e.g., blink an LED / UART heartbeat) to prove basic MCU/SoC execution.
4. **Peripherals**: Bring up external memories, PHYs, and high-speed interfaces one block at a time.
- **Rev B Log**: Document every bodge wire, cut trace, jumper change, and component swap in the bring-up log and carry every fix into the Rev B schematic/layout—untracked fixes are how the same bug ships twice.

---
<!-- SKR-TEK-PHASE-FENCE -->
## SKR Tek Phase Fence
- **Scope:** Post-fabrication bench bring-up and fault diagnosis ONLY. Stay inactive during Phases 0-5.
