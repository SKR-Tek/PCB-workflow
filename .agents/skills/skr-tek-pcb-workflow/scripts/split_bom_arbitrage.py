#!/usr/bin/env python3
"""
SKR Tek JLCPCB Economic PCBA vs. India DNP Cost Arbitrage & Split-BOM Generator

Applies SKR Tek's sourcing formula:
  JLC_Landed_INR = ((LCSC_Unit_USD * Qty) + Extended_Fee_USD + THT_Labor_USD) * USD_INR * DUTY_MULT
  India_Local_INR = (India_Unit_INR * Qty) + India_Alloc_Ship_INR

Enforces:
  1. Authorized India vendors ONLY: Robu.in, Robocraze, OnlyScrews
  2. Hand-solderability package gate (blocks QFN, DFN, BGA, WLCSP, LGA, 0402, 0201, fine-pitch LQFP)
  3. Outputs JLCPCB_Economy_PCBA_BOM.csv, India_Local_DNP_BOM.csv, and a Markdown cost report.

Expected Input CSV columns:
  Reference,Value,Footprint,MPN,LCSC_Part,Qty,Pins,Mount_Type,JLC_Tier,LCSC_Unit_USD,India_Vendor,India_SKU_URL,India_Unit_INR,India_Ship_INR
  (Mount_Type: SMD | THT | MECH; JLC_Tier: Basic | Preferred | Extended | NA)
"""

import argparse
import csv
import re
import sys
from pathlib import Path

USD_INR = 93.0
DUTY_MULT = 1.30
EXTENDED_FEE_USD = 3.07
THT_BASE_LABOR_USD = 3.58
THT_PER_JOINT_USD = 0.0164

AUTHORIZED_INDIA_VENDORS = {"robu.in", "robu", "robocraze", "onlyscrews"}

BLOCKED_HAND_SOLDER_PATTERNS = [
    r"\bQFN\b", r"\bDFN\b", r"\bBGA\b", r"\bWLCSP\b", r"\bLGA\b",
    r"\bSON\b", r"\bWSON\b", r"\b0402\b", r"\b0201\b", r"\b01005\b",
    r"LQFP.*P0\.[34]", r"TSSOP.*P0\.[34]", r"UFQFPN"
]


def is_hand_solderable(footprint: str, mount_type: str) -> tuple[bool, str]:
    mt = (mount_type or "").strip().upper()
    if mt in ("THT", "MECH"):
        return True, f"{mt} package eligible"
    fp = (footprint or "").strip()
    for pat in BLOCKED_HAND_SOLDER_PATTERNS:
        if re.search(pat, fp, flags=re.IGNORECASE):
            return False, f"Blocked by hand-solder gate ({pat})"
    return True, "SMD package hand-solderable (>=0603 / leaded)"


def parse_float(val, default=0.0):
    try:
        return float(str(val).strip())
    except (ValueError, TypeError):
        return default


def parse_int(val, default=0):
    try:
        return int(float(str(val).strip()))
    except (ValueError, TypeError):
        return default


def process_bom(input_csv: Path, out_dir: Path, build_qty: int = 1):
    out_dir.mkdir(parents=True, exist_ok=True)
    jlc_rows = []
    india_rows = []
    audit_lines = []

    total_jlc_if_all_jlc = 0.0
    total_jlc_final = 0.0
    total_india_final = 0.0

    with input_csv.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            ref = row.get("Reference", "").strip()
            val = row.get("Value", "").strip()
            fp = row.get("Footprint", "").strip()
            mpn = row.get("MPN", "").strip()
            lcsc = row.get("LCSC_Part", "").strip()
            qty_per_board = parse_int(row.get("Qty", 1), 1)
            total_qty = qty_per_board * build_qty
            pins = parse_int(row.get("Pins", 2), 2)
            mount_type = row.get("Mount_Type", "SMD").strip().upper()
            jlc_tier = row.get("JLC_Tier", "Basic").strip()
            lcsc_usd = parse_float(row.get("LCSC_Unit_USD", 0.0))

            india_vendor = row.get("India_Vendor", "").strip()
            india_url = row.get("India_SKU_URL", "").strip()
            india_unit_inr = parse_float(row.get("India_Unit_INR", 0.0))
            india_ship_inr = parse_float(row.get("India_Ship_INR", 0.0))

            if mount_type == "MECH" or india_vendor.lower() == "onlyscrews":
                india_cost = india_unit_inr * total_qty + india_ship_inr
                total_india_final += india_cost
                india_rows.append({
                    "Reference": ref, "Value": val, "Footprint": fp, "MPN": mpn,
                    "Total_Qty": total_qty, "Vendor": india_vendor or "OnlyScrews",
                    "SKU_URL": india_url, "Est_Cost_INR": round(india_cost, 2),
                    "Reason": "Mechanical BOM (OnlyScrews)"
                })
                audit_lines.append((ref, val, "India_DNP (Mech)", 0.0, india_cost, "Always OnlyScrews"))
                continue

            ext_fee = EXTENDED_FEE_USD if jlc_tier.lower() == "extended" else 0.0
            tht_fee = (THT_BASE_LABOR_USD + THT_PER_JOINT_USD * pins * total_qty) if mount_type == "THT" else 0.0
            jlc_landed_inr = ((lcsc_usd * total_qty) + ext_fee + tht_fee) * USD_INR * DUTY_MULT
            total_jlc_if_all_jlc += jlc_landed_inr

            vendor_ok = india_vendor.lower() in AUTHORIZED_INDIA_VENDORS and india_unit_inr > 0
            solder_ok, solder_note = is_hand_solderable(fp, mount_type)
            india_cost = (india_unit_inr * total_qty + india_ship_inr) if vendor_ok else float("inf")

            if vendor_ok and solder_ok and india_cost < jlc_landed_inr:
                total_india_final += india_cost
                india_rows.append({
                    "Reference": ref, "Value": val, "Footprint": fp, "MPN": mpn,
                    "Total_Qty": total_qty, "Vendor": india_vendor,
                    "SKU_URL": india_url, "Est_Cost_INR": round(india_cost, 2),
                    "Reason": f"Saves Rs.{jlc_landed_inr - india_cost:.2f} vs JLC ({jlc_tier}, {mount_type})"
                })
                audit_lines.append((ref, val, f"India_DNP ({india_vendor})", jlc_landed_inr, india_cost, solder_note))
            else:
                reason = "Cheaper/Basic on JLC"
                if vendor_ok and not solder_ok:
                    reason = solder_note
                elif not vendor_ok:
                    reason = "Not stocked at Robu/Robocraze"
                total_jlc_final += jlc_landed_inr
                jlc_rows.append({
                    "Comment": val, "Designator": ref, "Footprint": fp,
                    "LCSC Part #": lcsc, "MPN": mpn, "JLC_Tier": jlc_tier,
                    "Total_Qty": total_qty, "Est_Landed_INR": round(jlc_landed_inr, 2)
                })
                audit_lines.append((ref, val, f"JLCPCB ({jlc_tier})", jlc_landed_inr, india_cost if vendor_ok else 0.0, reason))

    jlc_csv = out_dir / "JLCPCB_Economy_PCBA_BOM.csv"
    india_csv = out_dir / "India_Local_DNP_BOM.csv"
    report_md = out_dir / "Arbitrage_Summary.md"

    with jlc_csv.open("w", encoding="utf-8", newline="") as f:
        fields = ["Comment", "Designator", "Footprint", "LCSC Part #", "MPN", "JLC_Tier", "Total_Qty", "Est_Landed_INR"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(jlc_rows)

    with india_csv.open("w", encoding="utf-8", newline="") as f:
        fields = ["Reference", "Value", "Footprint", "MPN", "Total_Qty", "Vendor", "SKU_URL", "Est_Cost_INR", "Reason"]
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(india_rows)

    savings = total_jlc_if_all_jlc - (total_jlc_final + total_india_final)
    lines = [
        f"# SKR Tek BOM Arbitrage Report (Build Qty: {build_qty})",
        "",
        f"- **FX Rate:** Rs. {USD_INR:.2f}/USD | **Customs/IGST Factor:** {DUTY_MULT:.2f}x",
        f"- **JLCPCB Economy PCBA Subtotal (Landed):** Rs. {total_jlc_final:,.2f} ({len(jlc_rows)} line items)",
        f"- **India Local DNP Subtotal (Robu/Robocraze/OnlyScrews):** Rs. {total_india_final:,.2f} ({len(india_rows)} line items)",
        f"- **Net Arbitrage Savings vs. All-JLC:** Rs. {savings:,.2f}",
        "",
        "| Ref | Value | Decision | JLC Landed (INR) | India Local (INR) | Gate Note |",
        "| :--- | :--- | :--- | ---: | ---: | :--- |",
    ]
    for ref, val, dec, jlc_c, ind_c, note in audit_lines:
        ind_str = f"Rs. {ind_c:,.2f}" if ind_c > 0 else "N/A"
        lines.append(f"| `{ref}` | {val} | **{dec}** | Rs. {jlc_c:,.2f} | {ind_str} | {note} |")

    report_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


def main():
    parser = argparse.ArgumentParser(description="Run SKR Tek JLCPCB Economic vs. India DNP BOM split.")
    parser.add_argument("input_csv", type=Path, help="Input BOM CSV")
    parser.add_argument("--out-dir", type=Path, default=Path("bom_outputs"), help="Output directory")
    parser.add_argument("--qty", type=int, default=5, help="Number of boards in build batch")
    args = parser.parse_args()
    process_bom(args.input_csv, args.out_dir, args.qty)


if __name__ == "__main__":
    main()
