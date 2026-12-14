"""
SKR Tek Deterministic PCB Sanity Audit v2.1 (Run with KiCad 10 python.exe)
Catches real P0/P1 hardware defects that pass ERC=0 and DRC=0:
  1. Orphan R/C-only nets (missing schematic junctions like floating EN/BOOT)
  2. Diode polarity dump (Pad 1 Cathode vs Pad 2 Anode on every D*)
  3. In1.Cu / In2.Cu signal track violations & locked track count
  4. Active SMDs placed on B.Cu (breaks JLCPCB Economic Top-only PCBA)
  5. Courtyard collisions & tight THT-to-SMD clearances (< 0.50 mm)
  6. Missing pull-ups on critical CS_n / EN / RST / BOOT nets
Usage:
  & "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb>
"""
import sys
import pcbnew

NM_PER_MM = 1_000_000.0

def get_fp_box_mm(fp, layer_id):
    """Return (x0, y0, x1, y1) in mm using courtyard polygon if available, else body bbox."""
    try:
        poly = fp.GetCourtyard(layer_id)
        if poly and poly.OutlineCount() > 0:
            b = poly.BBox()
            return (b.GetLeft() / NM_PER_MM, b.GetTop() / NM_PER_MM,
                    b.GetRight() / NM_PER_MM, b.GetBottom() / NM_PER_MM)
    except Exception:
        pass
    b = fp.GetBoundingBox(False, False)
    return (b.GetLeft() / NM_PER_MM, b.GetTop() / NM_PER_MM,
            b.GetRight() / NM_PER_MM, b.GetBottom() / NM_PER_MM)

def box_gap_mm(a, b):
    """Return edge-to-edge gap in mm (negative means overlap)."""
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    if dx > 0 and dy > 0:
        return (dx * dx + dy * dy) ** 0.5
    return max(dx, dy)

def main():
    if len(sys.argv) < 2:
        print("Usage: audit_netlist_sanity.py <board.kicad_pcb>")
        sys.exit(1)

    board = pcbnew.LoadBoard(sys.argv[1])
    tracks = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA)]
    vias   = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]

    in1_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In1.Cu"]
    in2_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In2.Cu"]
    locked_cnt = sum(1 for t in (tracks + vias) if t.IsLocked())

    bottom_smds = []
    net_to_pads = {}
    diodes = []
    fp_boxes = []

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        val = fp.GetValue()
        layer = board.GetLayerName(fp.GetLayer())
        is_dnp = fp.IsDNP() if hasattr(fp, "IsDNP") else False
        is_smd = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in fp.Pads())
        is_tht = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads())

        if layer == "B.Cu" and is_smd and not is_dnp:
            bottom_smds.append(f"{ref} ({val})")

        # Skip pure mechanical fiducials/testpoints from courtyard overlap noise
        if not ref.startswith(("TP", "FID", "H")):
            crt_layer = pcbnew.F_CrtYd if layer == "F.Cu" else pcbnew.B_CrtYd
            fp_boxes.append((ref, val, layer, is_tht, get_fp_box_mm(fp, crt_layer)))

        pad_map = {}
        for p in fp.Pads():
            pnum = p.GetNumber()
            net = p.GetNetname() or "<UNCONNECTED>"
            pad_map.setdefault(pnum, net)
            net_to_pads.setdefault(net, []).append(f"{ref}.{pnum}")

        if ref.startswith("D") and ref[1:].isdigit():
            diodes.append((ref, val, pad_map))

    # 1. Orphan R/C-only nets (classic missing schematic junction bug)
    orphan_rc = []
    for net, pads in sorted(net_to_pads.items()):
        if net.startswith(("Net-(C", "Net-(R")):
            refs = {p.split(".")[0] for p in pads}
            if len(refs) <= 2 and all(r[0] in ("R", "C") for r in refs):
                orphan_rc.append((net, pads))

    # 2. Critical control nets missing a resistor pull-up/down (EN, BOOT, CS_n)
    missing_res = []
    for net, pads in sorted(net_to_pads.items()):
        upper = net.upper()
        if any(k in upper for k in ("CS_N", "_CS", "RST", "EN_N", "BOOT")):
            has_r = any(p.split(".")[0].startswith("R") for p in pads)
            if not has_r:
                missing_res.append((net, pads))

    # 3. Courtyard collisions (any overlap < 0 mm, or THT-to-neighbor < 0.50 mm)
    collisions = []
    for i in range(len(fp_boxes)):
        r1, v1, l1, tht1, b1 = fp_boxes[i]
        for j in range(i + 1, len(fp_boxes)):
            r2, v2, l2, tht2, b2 = fp_boxes[j]
            if l1 != l2 and not (tht1 or tht2):
                continue
            gap = box_gap_mm(b1, b2)
            if gap < 0.0:
                collisions.append(("OVERLAP", gap, r1, r2))
            elif (tht1 or tht2) and gap < 0.50:
                collisions.append(("TIGHT_THT", gap, r1, r2))

    print("\n=== SKR TEK DETERMINISTIC PCB SANITY AUDIT v2.1 ===")
    print(f"Board           : {sys.argv[1]}")
    print(f"Copper Layers   : {board.GetCopperLayerCount()}")
    print(f"Tracks / Vias   : {len(tracks)} tracks, {len(vias)} vias ({locked_cnt} locked)")
    print(f"In1.Cu Signals  : {len(in1_tracks)}  [{'PASS' if len(in1_tracks)==0 else 'FAIL'}]")
    print(f"In2.Cu Signals  : {len(in2_tracks)}  [{'PASS' if len(in2_tracks)==0 else 'WARN'}]")
    print(f"B.Cu Active SMD : {len(bottom_smds)}  [{'PASS' if len(bottom_smds)==0 else 'FAIL'}]")
    if bottom_smds:
        print("  -> B.Cu SMDs:", ", ".join(bottom_smds))

    print(f"\n[1] Orphan R/C-Only Nets (Missing Junction Check): {len(orphan_rc)}")
    for net, pads in orphan_rc:
        print(f"  WARN  {net:26s} -> {', '.join(pads)}")

    print(f"\n[2] Critical CS/RST/EN/BOOT Nets Without Resistor: {len(missing_res)}")
    for net, pads in missing_res:
        print(f"  WARN  {net:26s} -> {', '.join(pads)}")

    print(f"\n[3] Courtyard Overlaps / Tight THT Gaps (<0.50 mm): {len(collisions)}")
    for kind, gap, r1, r2 in sorted(collisions, key=lambda x: x[1])[:25]:
        print(f"  {kind:9s} {r1:6s} <-> {r2:6s} : {gap:+.2f} mm")

    print(f"\n[4] Diode Polarity Dump (Verify Pad 1 Cathode vs Pad 2 Anode):")
    for ref, val, pmap in sorted(diodes, key=lambda x: int(x[0][1:])):
        pins = " | ".join(f"P{k}={v}" for k, v in sorted(pmap.items()))
        print(f"  {ref:4s} ({val:12s}): {pins}")

if __name__ == "__main__":
    main()
