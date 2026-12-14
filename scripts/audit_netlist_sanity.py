import sys
import pcbnew

def main():
    if len(sys.argv) < 2:
        print("Usage: audit_netlist_sanity.py <board.kicad_pcb>")
        sys.exit(1)

    board = pcbnew.LoadBoard(sys.argv[1])
    tracks = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA)]
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]

    in1_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In1.Cu"]
    in2_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In2.Cu"]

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
            net = p.GetNetname() or "<UNCONNECTED>"
            pad_map.setdefault(pnum, net)
            net_to_pads.setdefault(net, []).append(f"{ref}.{pnum}")

        if ref.startswith("D") and ref[1:].isdigit():
            diodes.append((ref, val, pad_map))

    orphan_rc = []
    for net, pads in sorted(net_to_pads.items()):
        if net.startswith("Net-(C") or net.startswith("Net-(R"):
            refs = {p.split(".")[0] for p in pads}
            if len(refs) <= 2 and all(r[0] in ("R", "C") for r in refs):
                orphan_rc.append((net, pads))

    print(f"Layers: {board.GetCopperLayerCount()} | Tracks: {len(tracks)} | Vias: {len(vias)}")
    print(f"In1.Cu signal tracks: {len(in1_tracks)} | In2.Cu signal tracks: {len(in2_tracks)}")
    print(f"B.Cu active SMDs: {len(bottom_smds)}")
    print(f"Orphan R/C nets: {len(orphan_rc)}")
    for net, pads in orphan_rc:
        print(f"  - {net}: {', '.join(pads)}")
    print("Diode pin nets:")
    for ref, val, pmap in sorted(diodes, key=lambda x: int(x[0][1:])):
        pins = ", ".join(f"P{k}={v}" for k, v in sorted(pmap.items()))
        print(f"  - {ref} ({val}): {pins}")

if __name__ == "__main__":
    main()
