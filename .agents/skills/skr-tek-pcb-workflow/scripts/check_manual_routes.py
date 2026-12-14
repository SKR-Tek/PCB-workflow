#!/usr/bin/env python3
"""
SKR Tek Phase 3 -> Phase 4 Gate: KiCad Manual Route Verification Script

Parses a KiCad 8/9/10 .kicad_pcb file and verifies which nets have been
manually re-routed and locked ('L' key -> '(locked yes)') vs. left as
unlocked AI-generated baseline routes.

Usage:
    python check_manual_routes.py path/to/board.kicad_pcb [--strict] [--json report.json] [--ignore-nets GND,VCC_3V3]
"""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path


def tokenize_sexpr(text: str):
    tokens = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch.isspace():
            i += 1
        elif ch in ("(", ")"):
            tokens.append(ch)
            i += 1
        elif ch == '"':
            j = i + 1
            buf = []
            while j < n:
                if text[j] == "\\" and j + 1 < n:
                    buf.append(text[j + 1])
                    j += 2
                elif text[j] == '"':
                    j += 1
                    break
                else:
                    buf.append(text[j])
                    j += 1
            tokens.append("".join(buf))
            i = j
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in ("(", ")"):
                j += 1
            tokens.append(text[i:j])
            i = j
    return tokens


def parse_top_level_blocks(tokens):
    """Yield top-level S-expression children inside (kicad_pcb ...)."""
    if not tokens or tokens[0] != "(":
        raise ValueError("Invalid KiCad PCB file: does not start with '('")
    idx = 2  # skip '(' and 'kicad_pcb'
    n = len(tokens)
    while idx < n and tokens[idx] != ")":
        if tokens[idx] == "(":
            depth = 0
            start = idx
            while idx < n:
                if tokens[idx] == "(":
                    depth += 1
                elif tokens[idx] == ")":
                    depth -= 1
                    if depth == 0:
                        idx += 1
                        break
                idx += 1
            yield tokens[start:idx]
        else:
            idx += 1


def inspect_block(block):
    """Extract tag, net_id, and locked status from a segment/arc/via block."""
    tag = block[1] if len(block) > 1 else ""
    net_id = None
    locked = False
    i = 2
    n = len(block)
    while i < n:
        tok = block[i]
        if tok == "(" and i + 1 < n:
            subtag = block[i + 1]
            if subtag == "net" and i + 2 < n:
                try:
                    net_id = int(block[i + 2])
                except ValueError:
                    pass
            elif subtag == "locked":
                if i + 2 < n and block[i + 2] == "no":
                    locked = False
                else:
                    locked = True
        elif tok == "locked":
            locked = True
        i += 1
    return tag, net_id, locked


def analyze_pcb(pcb_path: Path, ignore_nets=None):
    ignore_set = set(ignore_nets or [])
    text = pcb_path.read_text(encoding="utf-8")
    tokens = tokenize_sexpr(text)

    net_names = {}
    stats = defaultdict(lambda: {"seg_locked": 0, "seg_unlocked": 0, "via_locked": 0, "via_unlocked": 0})

    for block in parse_top_level_blocks(tokens):
        if len(block) < 3:
            continue
        tag = block[1]
        if tag == "net":
            try:
                nid = int(block[2])
                name = block[3] if len(block) > 3 and block[3] != ")" else f"NET_{nid}"
                net_names[nid] = name
            except ValueError:
                continue
        elif tag in ("segment", "arc", "via"):
            _, nid, locked = inspect_block(block)
            if nid is None or nid == 0:
                continue
            if tag in ("segment", "arc"):
                stats[nid]["seg_locked" if locked else "seg_unlocked"] += 1
            else:
                stats[nid]["via_locked" if locked else "via_unlocked"] += 1

    rows = []
    summary = {"total_routed_nets": 0, "human_locked_100": 0, "partially_edited": 0, "untouched_ai": 0, "ignored": 0}

    for nid, s in sorted(stats.items(), key=lambda kv: net_names.get(kv[0], f"NET_{kv[0]}")):
        name = net_names.get(nid, f"NET_{nid}")
        total_items = s["seg_locked"] + s["seg_unlocked"] + s["via_locked"] + s["via_unlocked"]
        locked_items = s["seg_locked"] + s["via_locked"]
        pct = (locked_items / total_items * 100.0) if total_items else 0.0

        if name in ignore_set:
            status = "IGNORED"
            summary["ignored"] += 1
        else:
            summary["total_routed_nets"] += 1
            if locked_items == total_items:
                status = "LOCKED_100%"
                summary["human_locked_100"] += 1
            elif locked_items == 0:
                status = "UNTOUCHED_AI"
                summary["untouched_ai"] += 1
            else:
                status = "PARTIAL"
                summary["partially_edited"] += 1

        rows.append({
            "net_id": nid,
            "net_name": name,
            "segments_locked": s["seg_locked"],
            "segments_unlocked": s["seg_unlocked"],
            "vias_locked": s["via_locked"],
            "vias_unlocked": s["via_unlocked"],
            "locked_pct": round(pct, 1),
            "status": status,
        })

    return summary, rows


def print_markdown_report(pcb_path: Path, summary: dict, rows: list):
    print(f"# SKR Tek Manual Route Verification Report: `{pcb_path.name}`\n")
    print(f"- **Total Audited Routed Nets:** {summary['total_routed_nets']}")
    print(f"- **100% Human-Locked:** {summary['human_locked_100']}")
    print(f"- **Partially Edited:** {summary['partially_edited']}")
    print(f"- **Untouched AI Baseline:** {summary['untouched_ai']}")
    if summary["ignored"]:
        print(f"- **Ignored Nets:** {summary['ignored']}")
    print()
    print("| Net Name | Segs (Lock/Tot) | Vias (Lock/Tot) | Locked % | Status |")
    print("| :--- | :---: | :---: | :---: | :--- |")
    for r in rows:
        seg_tot = r["segments_locked"] + r["segments_unlocked"]
        via_tot = r["vias_locked"] + r["vias_unlocked"]
        print(f"| `{r['net_name']}` | {r['segments_locked']}/{seg_tot} | {r['vias_locked']}/{via_tot} | {r['locked_pct']}% | **{r['status']}** |")


def main():
    parser = argparse.ArgumentParser(description="Audit locked (human-reviewed) vs unlocked (AI) traces in a KiCad PCB.")
    parser.add_argument("pcb_file", type=Path, help="Path to .kicad_pcb file")
    parser.add_argument("--strict", action="store_true", help="Exit with code 1 if any non-ignored net is not 100% locked")
    parser.add_argument("--json", dest="json_out", type=Path, help="Optional path to write JSON report")
    parser.add_argument("--ignore-nets", type=str, default="", help="Comma-separated net names to exclude from strict gate")
    args = parser.parse_args()

    if not args.pcb_file.exists():
        print(f"ERROR: File not found: {args.pcb_file}", file=sys.stderr)
        sys.exit(2)

    ignore = [x.strip() for x in args.ignore_nets.split(",") if x.strip()]
    summary, rows = analyze_pcb(args.pcb_file, ignore)
    print_markdown_report(args.pcb_file, summary, rows)

    if args.json_out:
        args.json_out.write_text(json.dumps({"summary": summary, "nets": rows}, indent=2), encoding="utf-8")

    if args.strict and (summary["partially_edited"] > 0 or summary["untouched_ai"] > 0):
        print("\n[GATE BLOCKED] Phase 4 blocked: unlocked AI routes remain. Lock all reviewed routes ('L') first.", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
