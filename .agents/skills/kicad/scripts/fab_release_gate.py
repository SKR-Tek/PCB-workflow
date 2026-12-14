#!/usr/bin/env python3
"""
Fabrication release gate for KiCad designs.

"Ready for fab?" check that consumes existing analyzer JSON outputs and
produces a structured pass/fail gate with categorized checks.

Usage:
    python3 fab_release_gate.py --schematic sch.json --pcb pcb.json
    python3 fab_release_gate.py --schematic sch.json --pcb pcb.json --gerbers gerbers.json
    python3 fab_release_gate.py --schematic sch.json --pcb pcb.json --text
    python3 fab_release_gate.py --schematic sch.json --pcb pcb.json --strict

Zero external dependencies — Python 3.10+ stdlib only.
"""

import argparse
import csv
import json
import os
import re
import sys
import time
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from kicad_core.fileio import atomic_write_text, json_load
from kicad_core.cli import envelope_type_error
from kicad_core.render import normalize_severity


GATE_VERSION = "2.0"


# ---------------------------------------------------------------------------
# Check result structure
# ---------------------------------------------------------------------------

def _check(category: str, check_id: str, status: str, message: str,
           details: Optional[Dict] = None) -> Dict[str, Any]:
    """Build a gate check result."""
    return {
        "category": category,
        "check_id": check_id,
        "status": status,  # pass, warn, fail, skip
        "message": message,
        "details": details,
    }


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_routing(pcb: Dict) -> List[Dict]:
    """Check PCB routing completeness."""
    conn = pcb.get("connectivity", {})
    total = conn.get("total_nets_with_pads", 0)
    unrouted = conn.get("unrouted_count", 0)
    complete = conn.get("routing_complete", False)

    if complete or unrouted == 0:
        if "connectivity_graph" in pcb:
            msg = f"All nets routed ({total}/{total})"
        else:
            msg = (f"Every multi-pad net has copper ({total} nets); run "
                   "analyze_pcb.py --full to check each pad is connected")
        return [_check("routing", "routing_completeness", "pass", msg)]

    # The analyzer moves its unrouted entries into findings[] as RT-001.
    unrouted_list = sorted({n for f in pcb.get("findings", [])
                            if isinstance(f, dict) and f.get("rule_id") == "RT-001"
                            for n in (f.get("nets") or [])[:1]}
                           | {u.get("net_name", "?") for u in conn.get("unrouted", [])})
    if not unrouted_list:
        return [_check("routing", "routing_completeness", "warn",
                        f"{unrouted} unrouted net(s) are counted without an RT-001 "
                        "finding; does the board's DRC ignore unconnected items?",
                        {"unrouted_count": unrouted, "unrouted_nets": []})]
    return [_check("routing", "routing_completeness", "fail",
                    f"{unrouted} unrouted net(s) out of {total}",
                    {"unrouted_count": unrouted, "unrouted_nets": unrouted_list})]


def check_bom(sch: Dict) -> List[Dict]:
    """Check BOM completeness — MPNs and footprints."""
    checks = []
    stats = sch.get("statistics", {})
    sourcing = sch.get("sourcing_audit", {})

    # MPN coverage
    missing_mpn = (sourcing.get("missing_mpn", [])
                   or stats.get("missing_mpn", []))
    total = stats.get("total_components", 0)

    if not missing_mpn:
        coverage = sourcing.get("mpn_coverage", f"{total}/{total}")
        checks.append(_check("bom", "mpn_coverage", "pass",
                              f"All components have MPNs ({coverage})"))
    else:
        checks.append(_check("bom", "mpn_coverage", "fail",
                              f"{len(missing_mpn)} component(s) missing MPN",
                              {"missing_mpn": missing_mpn[:20],
                               "coverage": sourcing.get("mpn_coverage", "?")}))

    # Footprint assignment
    missing_fp = stats.get("missing_footprint", [])
    if not missing_fp:
        checks.append(_check("bom", "footprint_assignment", "pass",
                              "All components have footprints assigned"))
    else:
        checks.append(_check("bom", "footprint_assignment", "fail",
                              f"{len(missing_fp)} component(s) missing footprint",
                              {"missing_footprint": missing_fp[:20]}))

    return checks


def check_dfm(pcb: Dict) -> List[Dict]:
    """Check DFM tier and violations."""
    # dfm_summary holds tier/metrics; violations are in findings[]
    dfm = pcb.get("dfm_summary", {})
    tier = dfm.get("dfm_tier", "unknown")
    violations = [f for f in pcb.get("findings", [])
                  if isinstance(f, dict) and f.get("category") == "dfm"]

    if tier == "standard":
        active = [v for v in violations
                  if not v.get("suppressed")
                  and normalize_severity(v.get("severity")) in ("error", "warning")]
        if not active:
            return [_check("dfm", "fab_capability", "pass",
                            "Design within standard fab capability")]
        rule_ids = sorted({str(v.get("rule_id", "?")) for v in active})
        v_summary = [{"rule_id": v.get("rule_id", "?"), "summary": v.get("summary")}
                     for v in active[:5]]
        return [_check("dfm", "fab_capability", "warn",
                        f"Standard fab tier; {len(active)} DFM warning(s): "
                        f"{', '.join(rule_ids)}",
                        {"dfm_tier": tier, "violations": v_summary})]
    elif tier == "advanced":
        v_summary = [{"parameter": v.get("parameter", v.get("rule_id", "?")),
                       "actual_mm": v.get("actual_mm"),
                       "limit_mm": v.get("standard_limit_mm")}
                      for v in violations[:5]]
        return [_check("dfm", "fab_capability", "warn",
                        f"Design requires advanced process tier ({len(violations)} violation(s))",
                        {"dfm_tier": tier, "violations": v_summary})]
    elif tier in ("challenging", "extreme"):
        v_summary = [{"parameter": v.get("parameter", v.get("rule_id", "?")),
                       "actual_mm": v.get("actual_mm"),
                       "limit_mm": v.get("advanced_limit_mm")}
                      for v in violations[:5]]
        return [_check("dfm", "fab_capability", "fail",
                        f"Design requires {tier} process — verify fab house capability",
                        {"dfm_tier": tier, "violations": v_summary})]
    else:
        metrics = dfm.get("metrics", {})
        if metrics:
            return [_check("dfm", "fab_capability", "pass",
                            f"DFM tier: {tier}")]
        return [_check("dfm", "fab_capability", "skip",
                        "No DFM data available")]


def check_documentation(pcb: Dict) -> List[Dict]:
    """Check board documentation (revision, board name)."""
    checks = []
    silk = pcb.get("silkscreen", {})
    doc_warnings = silk.get("documentation_warnings", [])

    # Revision
    has_rev_warning = any(w.get("type") == "missing_revision"
                          for w in doc_warnings)
    if has_rev_warning:
        checks.append(_check("documentation", "revision_marking", "warn",
                              "No revision marking found on silkscreen"))
    else:
        checks.append(_check("documentation", "revision_marking", "pass",
                              "Revision marking found"))

    # Board name
    has_name_warning = any(w.get("type") == "missing_board_name"
                           for w in doc_warnings)
    if has_name_warning:
        checks.append(_check("documentation", "board_name", "warn",
                              "No board name found on silkscreen"))
    else:
        checks.append(_check("documentation", "board_name", "pass",
                              "Board name found on silkscreen"))

    return checks


def check_consistency(sch: Dict, pcb: Dict) -> List[Dict]:
    """Check schematic ↔ PCB consistency."""
    checks = []
    sch_stats = sch.get("statistics", {})
    pcb_stats = pcb.get("statistics", {})

    # Component count comparison
    # Schematic count: total minus power symbols, test points, mounting holes, DNP
    sch_total = sch_stats.get("total_components", 0)
    types = sch_stats.get("component_types", {})
    # These are already excluded from total_components in the schematic analyzer
    # (power_symbol, power_flag, flag are filtered out). DNP parts are counted
    # separately but included in total.
    dnp = sch_stats.get("dnp_parts", 0)
    sch_placeable = sch_total - dnp

    pcb_fp = pcb_stats.get("footprint_count",
                            len(pcb.get("footprints", [])))

    fps = pcb.get("footprints")
    fps = [f for f in fps if isinstance(f, dict)] if isinstance(fps, list) else []
    board_only = sum(1 for f in fps if f.get("board_only"))
    pcb_dnp = sum(1 for f in fps if f.get("dnp") and not f.get("board_only"))
    pcb_fp -= board_only + pcb_dnp
    excluded = [f"{n} {what}" for n, what in ((board_only, "board-only"),
                                              (pcb_dnp, "DNP")) if n]
    pcb_label = (f"{pcb_fp} footprints" if not excluded else
                 f"{pcb_fp} footprints; {' and '.join(excluded)} not counted")

    comp_diff = abs(sch_placeable - pcb_fp)
    pct_diff = (comp_diff / max(sch_placeable, 1)) * 100

    if comp_diff == 0:
        checks.append(_check("consistency", "component_count", "pass",
                              f"Schematic ({sch_placeable} placeable) matches "
                              f"PCB ({pcb_label})"))
    elif comp_diff <= 3 or pct_diff <= 5:
        checks.append(_check("consistency", "component_count", "warn",
                              f"Small component count gap: schematic {sch_placeable} "
                              f"vs PCB {pcb_label} (diff {comp_diff})",
                              {"schematic_placeable": sch_placeable,
                               "pcb_footprints": pcb_fp, "difference": comp_diff}))
    else:
        checks.append(_check("consistency", "component_count", "fail",
                              f"Component count mismatch: schematic {sch_placeable} "
                              f"vs PCB {pcb_label} (diff {comp_diff}, {pct_diff:.0f}%)",
                              {"schematic_placeable": sch_placeable,
                               "pcb_footprints": pcb_fp, "difference": comp_diff}))

    # Net count comparison
    sch_nets = sch_stats.get("total_nets", 0)
    pcb_nets = pcb_stats.get("net_count",
                              pcb.get("connectivity", {}).get("total_nets_with_pads", 0))

    net_diff = abs(sch_nets - pcb_nets)
    if net_diff == 0:
        checks.append(_check("consistency", "net_count", "pass",
                              f"Net counts match ({sch_nets})"))
    elif net_diff <= 5:
        checks.append(_check("consistency", "net_count", "warn",
                              f"Small net count gap: schematic {sch_nets} "
                              f"vs PCB {pcb_nets} (diff {net_diff})",
                              {"schematic_nets": sch_nets, "pcb_nets": pcb_nets}))
    else:
        checks.append(_check("consistency", "net_count", "fail",
                              f"Net count mismatch: schematic {sch_nets} "
                              f"vs PCB {pcb_nets} (diff {net_diff})",
                              {"schematic_nets": sch_nets, "pcb_nets": pcb_nets}))

    return checks


_CRITICAL_LAYERS = {"F.Cu", "B.Cu", "F.Mask", "B.Mask", "Edge.Cuts"}


def _is_critical_layer(layer: str) -> bool:
    return (layer in _CRITICAL_LAYERS
            or re.fullmatch(r"In\d+\.Cu", layer) is not None)


def _pcb_has_holes(pcb: Optional[Dict]) -> Optional[bool]:
    """True/False when the PCB analysis says whether the board is drilled,
    None when it carries no (or only partial) hole facts."""
    if not isinstance(pcb, dict):
        return None
    stats = pcb.get("statistics")
    stats = stats if isinstance(stats, dict) else {}
    dfm = pcb.get("dfm_summary")
    metrics = dfm.get("metrics") if isinstance(dfm, dict) else None
    vias, tht = stats.get("via_count"), stats.get("tht_count")
    if ((isinstance(vias, int) and vias > 0) or (isinstance(tht, int) and tht > 0)
            or (isinstance(metrics, dict)
                and isinstance(metrics.get("min_drill_mm"), (int, float))
                and not isinstance(metrics.get("min_drill_mm"), bool))):
        return True
    if isinstance(vias, int) and isinstance(tht, int) and isinstance(metrics, dict):
        return False
    return None


def check_gerbers(gerber_data: Optional[Dict],
                  pcb: Optional[Dict] = None) -> List[Dict]:
    """Check Gerber layer completeness and alignment."""
    if not gerber_data:
        return [_check("gerbers", "layer_completeness", "skip",
                        "Gerber analysis not provided"),
                _check("gerbers", "layer_alignment", "skip",
                        "Gerber analysis not provided")]

    checks = []

    # Layer completeness
    completeness = gerber_data.get("completeness", {})
    if not isinstance(completeness, dict):
        completeness = {}
    if "missing" in completeness:
        missing = list(completeness.get("missing") or [])
        critical_missing = [l for l in missing if _is_critical_layer(l)]
    elif "missing_required" in completeness or "missing_recommended" in completeness:
        critical_missing = list(completeness.get("missing_required") or [])
        missing = critical_missing + list(completeness.get("missing_recommended") or [])
    else:
        missing = list(completeness.get("missing_layers") or [])
        critical_missing = [l for l in missing
                            if _is_critical_layer(l) or any(
                                k in l.upper() for k in
                                ("FRONT_COPPER", "BACK_COPPER", "BOARD_OUTLINE",
                                 "FRONT_SOLDERMASK", "BACK_SOLDERMASK"))]
    silk_missing = [l for l in missing
                    if any(k in l.upper() for k in ("SILK", "LEGEND"))]

    if not missing:
        status, message = "pass", "All expected layers present"
    elif critical_missing:
        status = "fail"
        message = f"Critical layers missing: {', '.join(critical_missing)}"
    elif silk_missing:
        status = "warn"
        message = f"Non-critical layers missing: {', '.join(silk_missing)}"
    else:
        status = "warn"
        message = f"Some layers missing: {', '.join(missing[:5])}"
    details = {"missing_layers": missing} if missing else None

    # The analyzer reports an open outline and a missing or empty drill file
    # as findings, not as missing layers.
    g_findings = [f for f in (gerber_data.get("findings") or [])
                  if isinstance(f, dict)]
    extra = []
    if any(f.get("rule_id") == "GR-005" for f in g_findings):
        extra.append(("fail", "Board outline is not closed"))
    drill = next((f for f in g_findings if f.get("rule_id") == "GR-003"), None)
    if drill is not None:
        problem = str(drill.get("summary") or "Drill file problem")
        holes = _pcb_has_holes(pcb)
        if holes is True:
            stats = (pcb or {}).get("statistics") or {}
            vias, tht = stats.get("via_count"), stats.get("tht_count")
            if (isinstance(vias, int) and vias > 0) or (isinstance(tht, int) and tht > 0):
                facts = f"{vias or 0} via(s) and {tht or 0} through-hole pad(s)"
            else:
                smallest = pcb["dfm_summary"]["metrics"]["min_drill_mm"]
                facts = f"drilled holes (smallest drill {smallest} mm)"
            extra.append(("fail", f"{problem}; the PCB has {facts}"))
        elif holes is None:
            extra.append(("warn", f"{problem}; PCB hole count unknown"))
    if extra:
        rank = {"pass": 0, "warn": 1, "fail": 2}
        status = max([status] + [e[0] for e in extra], key=rank.__getitem__)
        message = "; ".join(([message] if missing else []) + [e[1] for e in extra])
    checks.append(_check("gerbers", "layer_completeness", status, message, details))

    # Alignment
    alignment = gerber_data.get("alignment", {})
    aligned = alignment.get("aligned", True)
    if aligned:
        checks.append(_check("gerbers", "layer_alignment", "pass",
                              "Layer coordinate ranges consistent"))
    else:
        checks.append(_check("gerbers", "layer_alignment", "fail",
                              "Layer alignment issue detected — coordinate ranges inconsistent",
                              {"alignment": alignment}))

    return checks


def check_thermal(thermal_data: Optional[Dict]) -> List[Dict]:
    """Check for critical thermal findings."""
    if not thermal_data:
        return [_check("thermal", "thermal_risk", "skip",
                        "Thermal analysis not provided")]

    findings = thermal_data.get("findings", [])
    active = [f for f in findings if not f.get("suppressed")]
    # Accept both v1.4 (error/warning/info) and legacy (CRITICAL/HIGH/MEDIUM/LOW)
    # severities so cached pre-v1.4 thermal outputs still gate correctly.
    errors = [f for f in active if normalize_severity(f.get("severity")) == "error"]
    warnings = [f for f in active if normalize_severity(f.get("severity")) == "warning"]

    if errors:
        refs = [(f.get("components") or ["?"])[0] for f in errors[:3]]
        return [_check("thermal", "thermal_risk", "fail",
                        f"{len(errors)} error-severity thermal finding(s): {', '.join(refs)}",
                        {"error_count": len(errors), "warning_count": len(warnings)})]
    elif warnings:
        return [_check("thermal", "thermal_risk", "warn",
                        f"{len(warnings)} warning-severity thermal finding(s)",
                        {"warning_count": len(warnings)})]
    else:
        summary = thermal_data.get("summary") or {}
        score = summary.get("thermal_score")
        if score is None:
            reason = summary.get("skipped_reason") or "no components assessed"
            return [_check("thermal", "thermal_risk", "skip",
                            f"Thermal not scored: {reason}")]
        return [_check("thermal", "thermal_risk", "pass",
                        f"Thermal score {score}/100 — no error/warning findings")]


def check_emc(emc_data: Optional[Dict]) -> List[Dict]:
    """Check EMC risk (advisory only — never FAIL)."""
    if not emc_data:
        return [_check("emc", "emc_risk", "skip",
                        "EMC analysis not provided")]

    summary = emc_data.get("summary") or {}
    score = summary.get("emc_risk_score", 0)
    findings = emc_data.get("findings")
    if isinstance(findings, list):
        errors = sum(1 for f in findings
                     if isinstance(f, dict) and not f.get("suppressed")
                     and normalize_severity(f.get("severity")) == "error")
    else:
        errors = ((summary.get("by_severity") or {}).get("error")
                  or summary.get("critical") or 0)

    if errors > 0:
        return [_check("emc", "emc_risk", "warn",
                        f"EMC score {score}/100 — {errors} error finding(s) (advisory)",
                        {"emc_risk_score": score, "error_count": errors})]
    else:
        return [_check("emc", "emc_risk", "pass",
                        f"EMC score {score}/100 — no error findings")]


def _compute_trust_posture(sch, pcb, thermal_data, emc_data):
    """Aggregate trust_summary from all analyzer inputs into a gate posture.

    Returns a dict with overall trust_level, per-analyzer breakdown,
    aggregate confidence counts, and evidence blockers.
    """
    sources = []
    if sch:
        sources.append(('schematic', sch.get('trust_summary')))
    if pcb:
        sources.append(('pcb', pcb.get('trust_summary')))
    if thermal_data:
        sources.append(('thermal', thermal_data.get('trust_summary')))
    if emc_data:
        sources.append(('emc', emc_data.get('trust_summary')))

    sources = [(name, ts) for name, ts in sources if ts]
    if not sources:
        return None

    total = 0
    det = 0
    heu = 0
    ds_backed = 0
    unknown = 0
    for _, ts in sources:
        total += ts.get('total_findings', 0)
        bc = ts.get('by_confidence', {})
        det += bc.get('deterministic', 0)
        heu += bc.get('heuristic', 0)
        ds_backed += bc.get('datasheet_backed', 0)
        unknown += ts.get('unknown_confidence', 0)

    levels = [ts.get('trust_level', 'high') for _, ts in sources]
    if 'low' in levels:
        overall = 'low'
    elif 'mixed' in levels:
        overall = 'mixed'
    else:
        overall = 'high'

    blockers = []
    if unknown > 0:
        blockers.append(f"{unknown} findings with unknown confidence")
    if sch:
        bom_cov = (sch.get('trust_summary') or {}).get('bom_coverage')
        if bom_cov and bom_cov.get('mpn_pct', 100) < 50:
            blockers.append(f"Low MPN coverage ({bom_cov['mpn_pct']:.0f}%)")

    prov_values = [ts.get('provenance_coverage_pct', 0) for _, ts in sources
                   if ts.get('total_findings', 0) > 0]
    avg_prov = round(sum(prov_values) / len(prov_values), 1) if prov_values else 0.0

    posture = {
        'trust_level': overall,
        'total_findings': total,
        'by_confidence': {
            'deterministic': det,
            'heuristic': heu,
            'datasheet_backed': ds_backed,
        },
        'provenance_coverage_pct': avg_prov,
        'per_analyzer': {name: ts.get('trust_level', '?') for name, ts in sources},
    }
    if unknown:
        posture['unknown_confidence'] = unknown
    if blockers:
        posture['evidence_blockers'] = blockers

    return posture


# ---------------------------------------------------------------------------
# Gate orchestrator
# ---------------------------------------------------------------------------

_CRITICAL_CRITICAL_REF_RE = re.compile(r"^(U|IC|Q|D|Y|VR)\d", re.I)
_GERBER_EXTS = {
    ".gbr", ".gtl", ".gbl", ".gts", ".gbs", ".gto", ".gbo", ".gtp", ".gbp",
    ".gm1", ".gko", ".g1", ".g2", ".g3", ".g4", ".gd1", ".gg1",
}
_DRILL_EXTS = {".drl", ".xln", ".exc"}


def _resolve_release_dir(explicit_dir: Optional[str], sch: Dict, pcb: Dict) -> Optional[Path]:
    if explicit_dir:
        return Path(explicit_dir)
    for data in (pcb, sch):
        for sf in ((data or {}).get("inputs") or {}).get("source_files") or []:
            if isinstance(sf, str) and sf:
                cand = Path(sf).resolve().parent / "production_release"
                if cand.is_dir():
                    return cand
    cwd_cand = Path.cwd() / "production_release"
    if cwd_cand.is_dir():
        return cwd_cand
    return None


def _load_gate_profile(config_path: Optional[str], profile: Optional[str],
                       release_dir: Optional[Path], pcb: Dict) -> tuple:
    try:
        import project_config as pc
        search_dir = str(release_dir.parent) if release_dir else os.getcwd()
        for sf in ((pcb or {}).get("inputs") or {}).get("source_files") or []:
            if isinstance(sf, str) and sf:
                search_dir = str(Path(sf).resolve().parent)
                break
        cfg, _ = pc.load_unified_config(search_dir, explicit_path=config_path)
        return pc.get_profile_thresholds(cfg, profile=profile)
    except Exception:
        prof = profile or "industrial"
        return prof, {"require_avl_second_source": prof == "industrial"}


def _is_populated_val(val: str) -> bool:
    s = (val or "").strip()
    return bool(s) and s.lower() not in ("-", "na", "n/a", "none", "tbd", "~", "null")


def _parse_refs_cell(val: str) -> List[str]:
    return [t.strip() for t in re.split(r"[,\s;]+", val or "") if t.strip()]


def check_cm_release_artifacts(
    release_dir: Optional[str],
    sch: Dict,
    pcb: Dict,
    gerber_data: Optional[Dict] = None,
    config_path: Optional[str] = None,
    profile: Optional[str] = None,
    bom_path: Optional[str] = None,
    cpl_path: Optional[str] = None,
) -> List[Dict]:
    """CM-agnostic Phase 5 artifact completeness, AVL, and BOM/CPL 1:1 parity gate."""
    rdir = _resolve_release_dir(release_dir, sch, pcb)
    prof_name, thresholds = _load_gate_profile(config_path, profile, rdir, pcb)
    require_avl = bool(thresholds.get("require_avl_second_source", prof_name == "industrial"))

    if rdir is None or not rdir.is_dir():
        loc = release_dir or "production_release/"
        return [_check(
            "cm_release", "release_directory", "fail",
            f"CM release directory not found ({loc}); missing Gerbers/Drills, .d356, ODB++/IPC-2581, BOM, CPL, and fab/assembly PDFs",
            {"expected_dir": str(loc)},
        )]

    files = [p for p in rdir.rglob("*") if p.is_file()]
    checks: List[Dict] = []

    # 1. Gerbers + Excellon drills
    gbr_files = [p for p in files if p.suffix.lower() in _GERBER_EXTS]
    drl_files = [p for p in files if p.suffix.lower() in _DRILL_EXTS]
    zip_gbr = False
    zip_drl = False
    for zp in [p for p in files if p.suffix.lower() == ".zip" and "odb" not in p.name.lower()]:
        try:
            with zipfile.ZipFile(zp, "r") as zf:
                names = [n.lower() for n in zf.namelist()]
                if any(Path(n).suffix in _GERBER_EXTS for n in names):
                    zip_gbr = True
                if any(Path(n).suffix in _DRILL_EXTS for n in names):
                    zip_drl = True
        except Exception:
            pass
    has_gbr = bool(gbr_files) or zip_gbr or bool(gerber_data and not (gerber_data.get("completeness") or {}).get("missing_required"))
    has_drl = bool(drl_files) or zip_drl
    if has_gbr and has_drl:
        checks.append(_check(
            "cm_release", "cm_gerbers_drills", "pass",
            f"Gerbers ({len(gbr_files)} loose / zip={zip_gbr}) and Excellon drills ({len(drl_files)} loose / zip={zip_drl}) present",
        ))
    else:
        missing_parts = []
        if not has_gbr:
            missing_parts.append("Gerbers")
        if not has_drl:
            missing_parts.append("Excellon drills (.drl/.xln)")
        checks.append(_check(
            "cm_release", "cm_gerbers_drills", "fail",
            f"Missing required fabrication files: {', '.join(missing_parts)}",
        ))

    # 2. IPC-D-356 netlist (.d356)
    d356_files = [p for p in files if p.suffix.lower() == ".d356" and p.stat().st_size > 0]
    if d356_files:
        checks.append(_check(
            "cm_release", "cm_ipcd356", "pass",
            f"IPC-D-356 netlist present: {d356_files[0].name}",
        ))
    else:
        checks.append(_check(
            "cm_release", "cm_ipcd356", "fail",
            "Missing non-empty IPC-D-356 test netlist (*.d356)",
        ))

    # 3. ODB++ (.zip) OR IPC-2581 (.xml)
    odb_files = []
    for p in files:
        low = p.name.lower()
        if p.suffix.lower() in (".zip", ".tgz", ".gz") and "odb" in low and p.stat().st_size > 0:
            odb_files.append(p)
        elif p.suffix.lower() == ".zip" and p.stat().st_size > 0:
            try:
                with zipfile.ZipFile(p, "r") as zf:
                    if any("matrix/matrix" in n.lower() or n.lower().startswith("odb") for n in zf.namelist()):
                        odb_files.append(p)
            except Exception:
                pass
    ipc2581_files = []
    for p in files:
        if p.suffix.lower() == ".xml" and p.stat().st_size > 0:
            if "ipc2581" in p.name.lower() or "2581" in p.name.lower():
                ipc2581_files.append(p)
            else:
                try:
                    head = p.read_text(encoding="utf-8", errors="ignore")[:512]
                    if "IPC-2581" in head:
                        ipc2581_files.append(p)
                except Exception:
                    pass
    if odb_files or ipc2581_files:
        found_pkg = [p.name for p in (odb_files + ipc2581_files)]
        checks.append(_check(
            "cm_release", "cm_odb_or_ipc2581", "pass",
            f"Universal CM package present: {', '.join(found_pkg[:3])}",
        ))
    else:
        checks.append(_check(
            "cm_release", "cm_odb_or_ipc2581", "fail",
            "Missing ODB++ (*.zip) or IPC-2581 (*.xml) single-package manufacturing archive",
        ))

    # 4. BOM (with AVL check in industrial mode)
    bom_file = Path(bom_path) if bom_path else None
    if bom_file is None:
        csvs = [p for p in files if p.suffix.lower() == ".csv" and "bom" in p.name.lower()]
        pcba_boms = [p for p in csvs if "india" not in p.name.lower() and "dnp" not in p.name.lower()]
        bom_file = pcba_boms[0] if pcba_boms else (csvs[0] if csvs else None)

    bom_refs: Set[str] = set()
    if bom_file is None or not bom_file.is_file():
        checks.append(_check(
            "cm_release", "cm_bom_avl", "fail",
            "Missing BOM CSV in release package",
        ))
    else:
        with bom_file.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            headers_low = {h.strip().lower(): h for h in (reader.fieldnames or []) if h}
            rows = list(reader)
        has_avl_col = any(k in headers_low for k in ("alternate_mpn", "avl", "alt_mpn", "second_source"))
        missing_avl_refs = []
        for row in rows:
            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            dnp_flag = (norm.get("dnp") or norm.get("mount_type") or "").lower()
            if dnp_flag in ("1", "true", "yes", "dnp", "mech"):
                continue
            ref_cell = norm.get("designator") or norm.get("reference") or norm.get("references") or norm.get("ref") or norm.get("refdes") or ""
            refs = _parse_refs_cell(ref_cell)
            bom_refs.update(refs)
            if require_avl:
                alt_val = norm.get("alternate_mpn") or norm.get("avl") or norm.get("alt_mpn") or norm.get("second_source") or ""
                for r in refs:
                    if _CRITICAL_CRITICAL_REF_RE.match(r) and not _is_populated_val(alt_val):
                        missing_avl_refs.append(r)
        if not rows:
            checks.append(_check(
                "cm_release", "cm_bom_avl", "fail",
                f"BOM {bom_file.name} has 0 rows",
            ))
        elif require_avl and not has_avl_col:
            checks.append(_check(
                "cm_release", "cm_bom_avl", "fail",
                f"BOM {bom_file.name} missing required Alternate_MPN / AVL column for '{prof_name}' profile",
            ))
        elif require_avl and missing_avl_refs:
            checks.append(_check(
                "cm_release", "cm_bom_avl", "fail",
                f"{len(missing_avl_refs)} active/critical part(s) in {bom_file.name} lack Alternate_MPN/AVL ({prof_name} profile)",
                {"missing_avl_refs": missing_avl_refs[:20]},
            ))
        else:
            checks.append(_check(
                "cm_release", "cm_bom_avl", "pass",
                f"BOM {bom_file.name} valid ({len(bom_refs)} refs; AVL checked={require_avl})",
            ))

    # 5. CPL 1:1 parity
    cpl_file = Path(cpl_path) if cpl_path else None
    if cpl_file is None:
        cpl_cands = [
            p for p in files
            if p.suffix.lower() == ".csv" and any(k in p.name.lower() for k in ("cpl", "pos", "pnp", "centroid"))
        ]
        cpl_file = cpl_cands[0] if cpl_cands else None

    if cpl_file is None or not cpl_file.is_file():
        checks.append(_check(
            "cm_release", "cm_cpl_parity", "fail",
            "Missing Pick-and-Place CPL CSV (*CPL*.csv / *pos*.csv) in release package",
        ))
    else:
        with cpl_file.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            cpl_rows = list(reader)
        cpl_refs: Set[str] = set()
        for row in cpl_rows:
            norm = {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}
            ref_cell = norm.get("designator") or norm.get("reference") or norm.get("ref") or norm.get("refdes") or ""
            cpl_refs.update(_parse_refs_cell(ref_cell))
        if not cpl_refs:
            checks.append(_check(
                "cm_release", "cm_cpl_parity", "fail",
                f"CPL {cpl_file.name} has 0 placed designators",
            ))
        elif not bom_refs:
            checks.append(_check(
                "cm_release", "cm_cpl_parity", "fail",
                f"Cannot verify CPL 1:1 parity for {cpl_file.name}: BOM designator set is empty",
            ))
        else:
            missing_in_cpl = sorted(bom_refs - cpl_refs)
            extra_in_cpl = sorted(cpl_refs - bom_refs)
            if missing_in_cpl or extra_in_cpl:
                checks.append(_check(
                    "cm_release", "cm_cpl_parity", "fail",
                    f"BOM vs CPL 1:1 parity mismatch (missing in CPL: {len(missing_in_cpl)}, extra in CPL: {len(extra_in_cpl)})",
                    {"missing_in_cpl": missing_in_cpl[:15], "extra_in_cpl": extra_in_cpl[:15]},
                ))
            else:
                checks.append(_check(
                    "cm_release", "cm_cpl_parity", "pass",
                    f"BOM and CPL 1:1 parity verified ({len(cpl_refs)} designators)",
                ))

    # 6. Fab & Assembly PDFs
    pdfs = [p for p in files if p.suffix.lower() == ".pdf" and p.stat().st_size > 0]
    fab_pdfs = [p for p in pdfs if any(k in p.name.lower() for k in ("fab", "fabrication", "drill", "stackup"))]
    assy_pdfs = [p for p in pdfs if any(k in p.name.lower() for k in ("assy", "assembly", "f_fab", "placement"))]
    if fab_pdfs and assy_pdfs:
        checks.append(_check(
            "cm_release", "cm_fab_assembly_pdfs", "pass",
            f"Fab PDF ({fab_pdfs[0].name}) and Assembly PDF ({assy_pdfs[0].name}) present",
        ))
    else:
        missing_pdfs = []
        if not fab_pdfs:
            missing_pdfs.append("Fabrication drawing PDF (*fab*.pdf)")
        if not assy_pdfs:
            missing_pdfs.append("Assembly drawing PDF (*assembly*.pdf / *assy*.pdf)")
        checks.append(_check(
            "cm_release", "cm_fab_assembly_pdfs", "fail",
            f"Missing required manufacturing PDF(s): {', '.join(missing_pdfs)}",
        ))

    return checks


def run_gate(sch: Dict, pcb: Dict,
             gerber_data: Optional[Dict] = None,
             thermal_data: Optional[Dict] = None,
             emc_data: Optional[Dict] = None,
             strict: bool = False,
             release_dir: Optional[str] = None,
             config_path: Optional[str] = None,
             profile: Optional[str] = None,
             bom_path: Optional[str] = None,
             cpl_path: Optional[str] = None,
             ) -> Dict[str, Any]:
    """Run all gate checks and compute overall status."""
    t0 = time.monotonic()

    all_checks: List[Dict] = []
    all_checks.extend(check_routing(pcb))
    all_checks.extend(check_bom(sch))
    all_checks.extend(check_dfm(pcb))
    all_checks.extend(check_documentation(pcb))
    all_checks.extend(check_consistency(sch, pcb))
    all_checks.extend(check_gerbers(gerber_data, pcb))
    all_checks.extend(check_thermal(thermal_data))
    all_checks.extend(check_emc(emc_data))
    all_checks.extend(check_cm_release_artifacts(
        release_dir, sch, pcb, gerber_data=gerber_data,
        config_path=config_path, profile=profile,
        bom_path=bom_path, cpl_path=cpl_path,
    ))

    # Apply strict mode
    if strict:
        for c in all_checks:
            if c["status"] == "warn":
                c["status"] = "fail"

    # Compute summary
    counts = {"pass": 0, "warn": 0, "fail": 0, "skip": 0}
    for c in all_checks:
        counts[c["status"]] = counts.get(c["status"], 0) + 1

    if counts["fail"] > 0:
        overall = "FAIL"
    elif counts["warn"] > 0:
        overall = "WARN"
    elif counts["pass"] > 0:
        overall = "PASS"
    else:
        overall = "INCOMPLETE"

    elapsed = time.monotonic() - t0

    trust = _compute_trust_posture(sch, pcb, thermal_data, emc_data)

    result = {
        "gate_version": GATE_VERSION,
        "overall_status": overall,
        "summary": {
            "total_checks": len(all_checks),
            **counts,
        },
        "checks": all_checks,
        "elapsed_s": round(elapsed, 3),
    }
    if trust:
        result["trust_posture"] = trust
    return result


# ---------------------------------------------------------------------------
# Text report
# ---------------------------------------------------------------------------

_STATUS_ICONS = {
    "pass": "PASS",
    "warn": "WARN",
    "fail": "FAIL",
    "skip": "SKIP",
}

_OVERALL_ICONS = {
    "PASS": "PASS — Ready for fabrication",
    "WARN": "WARN — Review warnings before ordering",
    "FAIL": "FAIL — Issues must be resolved",
    "INCOMPLETE": "INCOMPLETE — Missing required inputs",
}


def format_text_report(result: Dict) -> str:
    """Format gate result as human-readable text."""
    lines = []
    overall = result["overall_status"]
    summary = result["summary"]

    lines.append("=" * 60)
    lines.append(f"FABRICATION RELEASE GATE — {_OVERALL_ICONS.get(overall, overall)}")
    lines.append("=" * 60)
    lines.append("")
    lines.append(f"  {summary['pass']} pass  {summary['warn']} warn  "
                 f"{summary['fail']} fail  {summary['skip']} skip")
    lines.append("")

    trust = result.get("trust_posture")
    if trust:
        level = trust["trust_level"]
        bc = trust["by_confidence"]
        total = trust["total_findings"]
        if total > 0:
            det_pct = round(100 * bc["deterministic"] / total)
            heu_pct = round(100 * bc["heuristic"] / total)
        else:
            det_pct = heu_pct = 0
        lines.append(f"  Trust: {level.upper()} — "
                     f"{det_pct}% deterministic, {heu_pct}% heuristic "
                     f"({total} findings)")
        prov = trust.get("provenance_coverage_pct", 0)
        lines.append(f"  Provenance: {prov}% of findings carry detector provenance")
        blockers = trust.get("evidence_blockers", [])
        if blockers:
            for b in blockers:
                lines.append(f"  Evidence blocker: {b}")
        lines.append("")

    # Group by category
    categories: Dict[str, List] = {}
    for c in result["checks"]:
        categories.setdefault(c["category"], []).append(c)

    for cat, cat_checks in categories.items():
        lines.append(f"--- {cat.upper()} ---")
        for c in cat_checks:
            icon = _STATUS_ICONS.get(c["status"], "????")
            lines.append(f"  [{icon}] {c['message']}")
            if c.get("details") and c["status"] in ("fail", "warn"):
                for k, v in c["details"].items():
                    if isinstance(v, list):
                        val = ", ".join(str(x) for x in v[:8])
                        if len(v) > 8:
                            val += f" (+{len(v)-8} more)"
                    else:
                        val = str(v)
                    lines.append(f"         {k}: {val}")
        lines.append("")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="Fabrication release gate for KiCad designs")
    parser.add_argument("--schematic", "-s", required=True,
                        help="Schematic analyzer JSON")
    parser.add_argument("--pcb", "-p", required=True,
                        help="PCB analyzer JSON")
    parser.add_argument("--gerbers", "-g", default=None,
                        help="Gerber analyzer JSON (optional)")
    parser.add_argument("--thermal", "-t", default=None,
                        help="Thermal analyzer JSON (optional)")
    parser.add_argument("--emc", "-e", default=None,
                        help="EMC analyzer JSON (optional)")
    parser.add_argument("--output", "-o",
                        help="Output JSON file (default: stdout)")
    parser.add_argument("--text", action="store_true",
                        help="Output human-readable text report")
    parser.add_argument("--compact", action="store_true",
                        help="Compact JSON output")
    parser.add_argument("--strict", action="store_true",
                        help="Treat warnings as failures")
    parser.add_argument("--release-dir", "-r", default=None,
                        help="CM release artifact directory (default: production_release/)")
    parser.add_argument("--config", "-c", default=None,
                        help="Path to unified .kicad-happy.json config")
    parser.add_argument("--profile", choices=("prototype", "industrial"), default=None,
                        help="Override active profile from config")
    parser.add_argument("--bom", default=None,
                        help="Explicit BOM CSV path (default: auto-detected in release dir)")
    parser.add_argument("--cpl", default=None,
                        help="Explicit CPL CSV path (default: auto-detected in release dir)")

    args = parser.parse_args(argv)
    if args.text:
        from kicad_core.cli import utf8_text_stdout
        utf8_text_stdout()

    def _load(flag, path, writer, expected):
        if not os.path.isfile(path):
            what = 'a directory' if os.path.isdir(path) else 'not found'
            parser.error(f'{flag} {path}: {what}; expected the JSON file '
                         f'{writer} writes (--output)')
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json_load(f)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            parser.error(f'{flag} {path}: not JSON ({e}); expected the JSON '
                         f'file {writer} writes (--output)')
        type_error = envelope_type_error(flag, path, data, expected, writer)
        if type_error:
            parser.error(type_error)
        return data

    sch = _load("--schematic", args.schematic, "analyze_schematic.py", "schematic")
    pcb = _load("--pcb", args.pcb, "analyze_pcb.py", "pcb")
    if not sch or not pcb:
        parser.error("--schematic and --pcb must be non-empty analyzer JSON")

    optional = {}
    for key, flag, writer, expected in (
            ("gerber_data", "--gerbers", "analyze_gerbers.py", "gerber"),
            ("thermal_data", "--thermal", "analyze_thermal.py", "thermal"),
            ("emc_data", "--emc", "analyze_emc.py", "emc")):
        path = getattr(args, flag[2:])
        optional[key] = _load(flag, path, writer, expected) if path else None
        if path and not optional[key]:
            parser.error(f"{flag} {path}: empty; expected the JSON file "
                         f"{writer} writes (--output)")

    result = run_gate(
        sch, pcb, strict=args.strict,
        release_dir=args.release_dir, config_path=args.config,
        profile=args.profile, bom_path=args.bom, cpl_path=args.cpl,
        **optional,
    )

    if args.text:
        print(format_text_report(result))
    elif args.output:
        indent = None if args.compact else 2
        atomic_write_text(args.output, json.dumps(result, indent=indent), follow_symlinks=False)
        overall = result["overall_status"]
        total = result["summary"]["total_checks"]
        print(f"Gate: {overall} — {total} checks → {args.output}",
              file=sys.stderr)
    else:
        indent = None if args.compact else 2
        json.dump(result, sys.stdout, indent=indent)
        print(file=sys.stdout)

    return 1 if result["overall_status"] == "FAIL" else 0


if __name__ == "__main__":
    from kicad_core.cli import utf8_stdio
    utf8_stdio()
    sys.exit(main())
