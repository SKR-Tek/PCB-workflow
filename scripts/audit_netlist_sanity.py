r"""
SKR Tek Blocking Pre-Fab Sanity, DFT & Mechanical Stress Audit (v3.0)
Run with KiCad 10 python.exe. Exits 0 on PASS, 1 on any HARD BLOCKER.
Checks:
  1. In1.Cu solid GND plane (0 signal tracks) & B.Cu active SMD ban
  2. Orphan R/C-only nets (missing schematic junctions)
  3. Critical CS/RST/EN/BOOT nets missing pull-up/down resistors
  4. Courtyard overlaps & tight THT clearances (threshold from unified .kicad-happy.json)
  5. DFT gate: Test-point presence, minimum pad diameter (>= 1.2 mm), single-side access
  6. Mechanical flex stress: MLCC capacitors within 3.0 mm of mounting holes or 1.5 mm of board edge
  7. Diode polarity dump for manual sign-off
Usage:
  & "C:\Program Files\KiCad\10.0\bin\python.exe" scripts\audit_netlist_sanity.py <board.kicad_pcb> [--config .kicad-happy.json] [--profile industrial|prototype]
"""
import json
import math
import sys
from pathlib import Path
import pcbnew

NM = 1_000_000.0


def _import_project_config():
    repo_root = Path(__file__).resolve().parent.parent
    kicad_scripts = repo_root / ".agents" / "skills" / "kicad" / "scripts"
    if kicad_scripts.is_dir() and str(kicad_scripts) not in sys.path:
        sys.path.insert(0, str(kicad_scripts))
    try:
        import project_config
        return project_config
    except Exception:
        return None


def load_thresholds(cfg_path=None, search_dir=".", profile=None):
    defaults = {
        "min_tht_clearance_mm": 0.50,
        "min_tp_diameter_mm": 1.20,
        "min_tp_count": 3,
        "mlcc_hole_keepout_mm": 3.00,
        "mlcc_edge_keepout_mm": 1.50,
        "enforce_top_only_smd": True,
    }
    pc = _import_project_config()
    if pc is not None:
        cfg, src = pc.load_unified_config(str(search_dir), explicit_path=cfg_path)
        prof_name, prof = pc.get_profile_thresholds(cfg, profile=profile)
        for k in list(defaults.keys()):
            if k in prof:
                defaults[k] = prof[k]
        return defaults, f"{src} ({prof_name})"

    candidates = [Path(cfg_path)] if cfg_path else [
        Path(search_dir) / ".kicad-happy.json",
        Path(".kicad-happy.json"),
        Path(search_dir) / "review_config.json",
        Path("review_config.json"),
    ]
    p = next((c for c in candidates if c.exists()), None)
    if p is None:
        return defaults, "defaults"
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        prof_name = profile or data.get("active_profile", "industrial")
        prof = data.get("profiles", {}).get(prof_name, {})
        for k in list(defaults.keys()):
            if k in prof:
                defaults[k] = prof[k]
        return defaults, f"{p.name} ({prof_name})"
    except Exception as exc:
        print(f"WARN: Failed to parse {p}: {exc}; using defaults.")
        return defaults, "defaults"

def get_fp_box_mm(fp, layer_id):
    try:
        poly = fp.GetCourtyard(layer_id)
        if poly and poly.OutlineCount() > 0:
            b = poly.BBox()
            return (b.GetLeft() / NM, b.GetTop() / NM, b.GetRight() / NM, b.GetBottom() / NM)
    except Exception:
        pass
    b = fp.GetBoundingBox(False, False)
    return (b.GetLeft() / NM, b.GetTop() / NM, b.GetRight() / NM, b.GetBottom() / NM)

def box_gap_mm(a, b):
    dx = max(b[0] - a[2], a[0] - b[2])
    dy = max(b[1] - a[3], a[1] - b[3])
    return math.hypot(dx, dy) if (dx > 0 and dy > 0) else max(dx, dy)

def main():
    if len(sys.argv) < 2:
        print("Usage: audit_netlist_sanity.py <board.kicad_pcb> [--config .kicad-happy.json] [--profile industrial|prototype]")
        sys.exit(2)

    pcb_path = sys.argv[1]
    cfg_path = None
    profile = None
    if "--config" in sys.argv:
        idx = sys.argv.index("--config")
        if idx + 1 < len(sys.argv):
            cfg_path = sys.argv[idx + 1]
    if "--profile" in sys.argv:
        idx = sys.argv.index("--profile")
        if idx + 1 < len(sys.argv):
            profile = sys.argv[idx + 1]

    cfg, cfg_src = load_thresholds(cfg_path, search_dir=Path(pcb_path).resolve().parent, profile=profile)
    board = pcbnew.LoadBoard(pcb_path)
    board_bbox = board.GetBoardEdgesBoundingBox()
    bx0, by0, bx1, by1 = (board_bbox.GetLeft() / NM, board_bbox.GetTop() / NM,
                          board_bbox.GetRight() / NM, board_bbox.GetBottom() / NM)

    tracks = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA)]
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    in1_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In1.Cu"]
    in2_tracks = [t for t in tracks if board.GetLayerName(t.GetLayer()) == "In2.Cu"]

    blockers = []
    warnings = []
    bottom_smds = []
    net_to_pads = {}
    diodes = []
    fp_boxes = []
    mounting_holes = []
    mlccs = []
    test_points = []

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        val = fp.GetValue()
        fpid = str(fp.GetFPID().GetLibItemName())
        layer = board.GetLayerName(fp.GetLayer())
        pos = fp.GetPosition()
        px, py = pos.x / NM, pos.y / NM
        is_dnp = fp.IsDNP() if hasattr(fp, "IsDNP") else False
        is_smd = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_SMD for p in fp.Pads())
        is_tht = any(p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH for p in fp.Pads())

        if layer == "B.Cu" and is_smd and not is_dnp:
            bottom_smds.append(f"{ref} ({val})")

        if ref.startswith("H") or "MountingHole" in fpid:
            mounting_holes.append((ref, px, py))
        if ref.startswith("C") and is_smd and not is_dnp:
            mlccs.append((ref, val, px, py))
        if ref.startswith("TP") or "TestPoint" in fpid:
            min_pad = min((min(p.GetSize().x, p.GetSize().y) / NM for p in fp.Pads()), default=0.0)
            test_points.append((ref, layer, min_pad))

        if not ref.startswith(("TP", "FID", "H")) and "MountingHole" not in fpid:
            crt_layer = pcbnew.F_CrtYd if layer == "F.Cu" else pcbnew.B_CrtYd
            fp_boxes.append((ref, layer, is_tht, get_fp_box_mm(fp, crt_layer)))

        pad_map = {}
        for p in fp.Pads():
            pnum = p.GetNumber()
            net = p.GetNetname() or "<UNCONNECTED>"
            pad_map.setdefault(pnum, net)
            net_to_pads.setdefault(net, []).append(f"{ref}.{pnum}")

        if ref.startswith("D") and ref[1:].isdigit():
            diodes.append((ref, val, pad_map))

    # 1. Hard Plane & Bottom SMD gates
    if len(in1_tracks) > 0:
        blockers.append(f"In1.Cu has {len(in1_tracks)} signal tracks (must be 0)")
    if cfg["enforce_top_only_smd"] and bottom_smds:
        blockers.append(f"Active B.Cu SMDs detected: {', '.join(bottom_smds)}")

    # 2. Orphan R/C nets (missing schematic junctions)
    orphan_rc = []
    for net, pads in sorted(net_to_pads.items()):
        if net.startswith(("Net-(C", "Net-(R")):
            refs = {p.split(".")[0] for p in pads}
            if len(refs) <= 2 and all(r[0] in ("R", "C") for r in refs):
                orphan_rc.append((net, pads))
    if orphan_rc:
        blockers.append(f"{len(orphan_rc)} orphan R/C-only nets (likely missing schematic junction)")

    # 3. Critical CS/RST/EN/BOOT nets without resistors (ignore intentional unconnected- pins)
    missing_res = []
    for net, pads in sorted(net_to_pads.items()):
        if net.lower().startswith("unconnected-"):
            continue
        upper = net.upper()
        if any(k in upper for k in ("CS_N", "_CS", "RST", "EN_N", "BOOT")):
            if not any(p.split(".")[0].startswith("R") for p in pads):
                missing_res.append((net, pads))
    if missing_res:
        blockers.append(f"{len(missing_res)} critical CS/RST/EN/BOOT nets lack pull-up/down resistor")

    # 4. Courtyard overlaps & tight THT gaps
    overlaps, tight_tht = [], []
    for i in range(len(fp_boxes)):
        r1, l1, tht1, b1 = fp_boxes[i]
        for j in range(i + 1, len(fp_boxes)):
            r2, l2, tht2, b2 = fp_boxes[j]
            if l1 != l2 and not (tht1 or tht2):
                continue
            gap = box_gap_mm(b1, b2)
            if gap < -0.15:
                overlaps.append((gap, r1, r2))
            elif (tht1 or tht2) and gap < cfg["min_tht_clearance_mm"]:
                tight_tht.append((gap, r1, r2))
    if overlaps:
        blockers.append(f"{len(overlaps)} courtyard overlaps (< -0.15 mm)")
    if tight_tht:
        warnings.append(f"{len(tight_tht)} tight THT gaps (< {cfg['min_tht_clearance_mm']} mm)")

    # 5. DFT Gate (Test points)
    tp_layers = {l for _, l, _ in test_points}
    small_tps = [(r, d) for r, _, d in test_points if d < cfg["min_tp_diameter_mm"]]
    if len(test_points) < cfg["min_tp_count"]:
        blockers.append(f"DFT FAIL: only {len(test_points)} test points (min {cfg['min_tp_count']})")
    if len(tp_layers) > 1:
        warnings.append(f"DFT WARN: test points split across layers {sorted(tp_layers)} (prefer single-side pogo access)")
    if small_tps:
        blockers.append(f"DFT FAIL: {len(small_tps)} test points below {cfg['min_tp_diameter_mm']} mm pad diameter")

    # 6. Mechanical Flex Stress (MLCC near mounting holes or board edges)
    flex_risks = []
    for ref, val, cx, cy in mlccs:
        for href, hx, hy in mounting_holes:
            dist = math.hypot(cx - hx, cy - hy)
            if dist < cfg["mlcc_hole_keepout_mm"]:
                flex_risks.append(f"{ref} ({val}) is {dist:.2f} mm from {href} (< {cfg['mlcc_hole_keepout_mm']} mm)")
        edge_dist = min(cx - bx0, bx1 - cx, cy - by0, by1 - cy)
        if bx1 > bx0 and edge_dist < cfg["mlcc_edge_keepout_mm"]:
            flex_risks.append(f"{ref} ({val}) is {edge_dist:.2f} mm from board edge (< {cfg['mlcc_edge_keepout_mm']} mm)")
    if flex_risks:
        warnings.append(f"{len(flex_risks)} MLCC flex-stress risks near mounting holes/edges")

    print("\n=== SKR TEK BLOCKING PCB SANITY, DFT & FLEX AUDIT v3.0 ===")
    print(f"Board           : {pcb_path}")
    print(f"Config Source   : {cfg_src}")
    print(f"Layers / Tracks : {board.GetCopperLayerCount()}L | {len(tracks)} tracks | {len(vias)} vias")
    print(f"In1.Cu / In2.Cu : {len(in1_tracks)} / {len(in2_tracks)} signal tracks")
    print(f"B.Cu Active SMD : {len(bottom_smds)} | Test Points: {len(test_points)} ({sorted(tp_layers)})")

    if orphan_rc:
        print("\n[BLOCKER] Orphan R/C Nets:")
        for net, pads in orphan_rc:
            print(f"  - {net}: {', '.join(pads)}")
    if missing_res:
        print("\n[BLOCKER] Critical Control Nets Without Resistor:")
        for net, pads in missing_res:
            print(f"  - {net}: {', '.join(pads)}")
    if overlaps:
        print("\n[BLOCKER] Courtyard Overlaps (< -0.15 mm):")
        for gap, r1, r2 in sorted(overlaps)[:15]:
            print(f"  - {r1} <-> {r2}: {gap:+.2f} mm")
    if flex_risks:
        print("\n[WARN] MLCC Flex-Stress Proximity:")
        for item in flex_risks[:15]:
            print(f"  - {item}")

    print("\n[INFO] Diode Polarity Dump:")
    for ref, val, pmap in sorted(diodes, key=lambda x: int(x[0][1:])):
        pins = " | ".join(f"P{k}={v}" for k, v in sorted(pmap.items()))
        print(f"  - {ref:4s} ({val:12s}): {pins}")

    print("\n--- GATE SUMMARY ---")
    for b in blockers:
        print(f"  [FAIL] {b}")
    for w in warnings:
        print(f"  [WARN] {w}")

    if blockers:
        print(f"\nRESULT: BLOCKED ({len(blockers)} hard failures)")
        sys.exit(1)
    print("\nRESULT: PASS (0 hard failures)")
    sys.exit(0)

if __name__ == "__main__":
    main()
