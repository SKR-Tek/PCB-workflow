import json, subprocess, sys, os
from pathlib import Path
import pcbnew

KICAD_CLI = r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"

def run_cli_json(args, out_json, env):
    subprocess.run([KICAD_CLI, *args, "--format", "json", "-o", str(out_json)],
                   env=env, check=False, capture_output=True)
    return json.loads(Path(out_json).read_text(encoding="utf-8")) if Path(out_json).exists() else {}

def audit_board(name, sch_path, pcb_path, tmp_dir):
    env = os.environ.copy()
    # Run ERC and DRC
    erc_data = run_cli_json(["sch", "erc", "--severity-all", str(sch_path)], tmp_dir / f"{name}_erc.json", env)
    drc_data = run_cli_json(["pcb", "drc", "--schematic-parity", "--severity-all", str(pcb_path)], tmp_dir / f"{name}_drc.json", env)

    erc_errs = sum(1 for s in erc_data.get("sheets", []) for v in s.get("violations", []) if v.get("severity") == "error")
    drc_errs = sum(1 for v in drc_data.get("violations", []) if v.get("severity") == "error")
    unconn = len(drc_data.get("unconnected_items", []))

    # Extract geometry metrics via pcbnew
    board = pcbnew.LoadBoard(str(pcb_path))
    tracks = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_TRACK) and not isinstance(t, pcbnew.PCB_VIA)]
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
    total_len_mm = sum(t.GetLength() for t in tracks) / 1e6
    in1_tracks = sum(1 for t in tracks if board.GetLayerName(t.GetLayer()) == "In1.Cu")
    usb_lens = {}
    for t in tracks:
        net = t.GetNetname()
        if "USB_D" in net.upper():
            usb_lens[net] = usb_lens.get(net, 0.0) + t.GetLength() / 1e6

    return {
        "Board": name,
        "Copper Layers": board.GetCopperLayerCount(),
        "Footprints": len(board.GetFootprints()),
        "ERC Errors": erc_errs,
        "DRC Errors": drc_errs,
        "Unconnected": unconn,
        "Track Count": len(tracks),
        "Total Length (mm)": round(total_len_mm, 1),
        "Via Count": len(vias),
        "In1.Cu Signal Tracks": in1_tracks,
        "USB Nets (mm)": {k: round(v, 2) for k, v in usb_lens.items()},
    }

if __name__ == "__main__":
    # Usage: python.exe compare_pcbs.py <schA> <pcbA> <schB> <pcbB>
    tmp = Path("pcb_compare_out"); tmp.mkdir(exist_ok=True)
    a = audit_board("Board_A_Generic18", sys.argv[1], sys.argv[2], tmp)
    b = audit_board("Board_B_SKRTek", sys.argv[3], sys.argv[4], tmp)

    print(f"| Metric | {a['Board']} | {b['Board']} |")
    print("| :--- | ---: | ---: |")
    for k in a:
        if k != "Board":
            print(f"| {k} | {a[k]} | {b[k]} |")