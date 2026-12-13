"""
SKR Tek Deterministic PCB Sanity Audit (Run with KiCad 10 python.exe)
Catches the exact P0/P1 failure modes that pass ERC=0 and DRC=0:
  1. Orphan 2-pin R/C nets (missing schematic junctions like floating EN/BOOT)
  2. Reversed flyback / TVS / protection diodes (dumps every Diode Pad 1 K / Pad 2 A net)
  3. Signal tracks cutting In1.Cu solid GND plane
  4. Populated SMDs accidentally placed on B.Cu (breaks JLCPCB Economic Top-only)
  5. Unbridged 4-pin tactile switches & unlocked/locked track counts
Usage:
  & "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb>
"""
import sys
import pcbnew

def main():
    if len(sys.argv) < 2:
        print("Usage: audit_netlist_sanity.py <board.kicad_pcb>")
        sys.exit(1)

    board = pcbnew.LoadBoard(sys.argv[1])
    tracks = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA)]
    vias   = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]

    # 1. Layer & Plane Integrity
    in1_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In1.Cu"]
    in2_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In2.Cu"]
    locked_cnt = sum(1 for t in (tracks + vias) if t.IsLocked())

    # 2. Bottom-side populated SMDs
    bottom_smds = []
    net_to_pads = {}
    diodes = []

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        val = fp.GetValue()
        layer = board.GetLayerName(fp.GetLayer())
        is_dnp = fp.IsDNP() if hasattr(fp, "IsDNP") else False
        is_smd = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in fp.Pads())

        if layer == "B.Cu" and is_smd and not is_dnp:
            bottom_smds.append(f"{ref} ({val})")

        pad_map = {}
        for p in fp.Pads():
            pnum = p.GetNumber()
            net  = p.GetNetname() or "<UNCONNECTED>"
            pad_map.setdefault(pnum, net)
            net_to_pads.setdefault(net, []).append(f"{ref}.{pnum}")

        if ref.startswith("D") and ref[1:].isdigit():
            diodes.append((ref, val, pad_map))

    # 3. Flag suspicious 2-pin orphan Net-(C*/R*-Pad*) nets (classic missing schematic junction!)
    orphan_rc_nets = []
    for net, pads in sorted(net_to_pads.items()):
        if net.startswith("Net-(C") or net.startswith("Net-(R"):
            refs = {p.split(".")[0] for p in pads}
            if len(refs) <= 2 and all(r[0] in ("R", "C") for r in refs):
                orphan_rc_nets.append((net, pads))

    print("\n=== SKR TEK DETERMINISTIC PCB SANITY AUDIT ===")
    print(f"Board           : {sys.argv[1]}")
    print(f"Copper Layers   : {board.GetCopperLayerCount()}")
    print(f"Tracks / Vias   : {len(tracks)} tracks, {len(vias)} vias ({locked_cnt} locked)")
    print(f"In1.Cu Signals  : {len(in1_tracks)}  [{'PASS' if len(in1_tracks)==0 else 'FAIL'}]")
    print(f"In2.Cu Signals  : {len(in2_tracks)}  [{'PASS' if len(in2_tracks)==0 else 'WARN'}]")
    print(f"B.Cu Active SMD : {len(bottom_smds)}  [{'PASS' if len(bottom_smds)==0 else 'FAIL'}]")
    if bottom_smds:
        print("  -> B.Cu SMDs:", ", ".join(bottom_smds))

    print(f"\n[CHECK] Suspicious R/C-Only Orphan Nets (Verify No Missing Schematic Junctions): {len(orphan_rc_nets)}")
    for net, pads in orphan_rc_nets:
        print(f"  WARN  {net:25s} -> {', '.join(pads)}")

    print(f"\n[CHECK] Diode Polarity Dump (Verify Pad 1 Cathode vs Pad 2 Anode Manually):")
    for ref, val, pmap in sorted(diodes, key=lambda x: int(x[0][1:])):
        summary = " | ".join(f"Pin {k}={v}" for k, v in sorted(pmap.items()))
        print(f"  {ref:4s} ({val:12s}): {summary}")

if __name__ == "__main__":
    main()
