#!/usr/bin/env python3
"""Lifecycle + stock gate for candidate parts, before any design work is spent on them.

  part_gate.py TPS61088 TPS61088-Q1 BQ25606 C316138 ... [--project DIR] [--per-board 3 | --need 50] [--region R]
  pbpaste | part_gate.py --from-text                  # pasted text, e.g. WEBENCH's TABLE VIEW: part numbers are found

Stock is looked up in the project's region from its sourcing.json (sourcing.py; found from --project, default the
current folder, up to the repository root), with --region passed explicitly to jlcimport-cli: there is no default
region, and stock in the other warehouse does not count (shown beside a short part, labelled as such). The required
stock is per-board count x boards x (1 + attrition) from sourcing.json, at least its stock policy, or --need.

For each device name it prints:
- lifecycle from the manufacturer's product page, where that can be read automatically (TI: ti.com/product/<NAME>,
  the page's status tag: ACTIVE / NRND / LAST TIME BUY / OBSOLETE / PREVIEW). An orderable number is cut back to its
  device page (TPS61089RNRR -> TPS61089; TPS7A1633QDGNRQ1 -> TPS7A16-Q1) and the page used is printed. A page found
  only by dropping something may be another device: a fixed-voltage code from the middle (TLV75518PDRVR -> TLV755P),
  everything from the first "-", "." or "/" (LP5907MFX-3.3/NOPB -> LP5907), or the automotive grade (a plain page for
  a ...Q1 orderable). It counts only when ti.com lists the orderable number under it
  (ti.com/product/TLV755P/part-details/TLV75518PDRVR answers 200); otherwise its status gets a "?" (ACTIVE? (as
  TLV755P, found only by dropping '18' ...)) and fails the gate, whatever the status (also "unknown"), until the
  device is confirmed by hand. No product page for any of those (HTTP 404) is reported as SUSPECT: treat the part as
  discontinued until the manufacturer says otherwise. Other vendors: "check by hand" (open the product page and
  record the status);
- every orderable LCSC variant of that exact device in the project's region, with stock (an LCSC C-number is looked
  up as exactly that part).
  Variants are kept apart: an automotive "-Q1" device is a different part with its own datasheet (equations, limits,
  Rds(on) can differ), so a "-Q1" query only matches orderable numbers ending in Q1, and a plain query excludes them.
Exit 1 if any part is SUSPECT/NRND/OBSOLETE/LAST TIME BUY, has an unconfirmed ("?") status, or has less stock than
--need.

Why: distributor stock is not evidence a part is still made (a discontinued part showed 7,130 units at LCSC), and a
design tool's top picks may have no stock at all. Run this on every candidate before customising a design around it,
and again right before ordering, and present every candidate to the user with its stock, region and date (the
first output line). Results are a snapshot.
"""
import argparse, csv, http.client, os, re, sys, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sourcing  # noqa: E402

_DEFAULT_PROFILES = {
    'prototype': {
        'mlcc_voltage_derating_max': 0.70,
        'resistor_power_derating_max': 0.70,
        'require_avl_second_source': False,
    },
    'industrial': {
        'mlcc_voltage_derating_max': 0.50,
        'resistor_power_derating_max': 0.50,
        'require_avl_second_source': True,
    },
}
_PKG_POWER_W = {
    '0201': 0.05, '0402': 0.0625, '0603': 0.10, '0805': 0.125,
    '1206': 0.25, '1210': 0.50, '2010': 0.75, '2512': 1.00,
}
_ACTIVE_CRITICAL_REF_RE = re.compile(r'^(U|IC|Q|D|Y|VR)\d', re.I)


def load_profile_gate_config(search_dir=None, config_path=None, profile=None):
    """Load unified .kicad-happy.json profile thresholds and rail voltage map.

    Returns (found_explicit_or_file: bool, profile_name: str, thresholds: dict, rail_voltages: dict).
    """
    kicad_scripts = Path(__file__).resolve().parent.parent.parent / 'kicad' / 'scripts'
    if kicad_scripts.is_dir() and str(kicad_scripts) not in sys.path:
        sys.path.insert(0, str(kicad_scripts))
    s_dir = str(search_dir or os.getcwd())
    try:
        import project_config as pc
        cfg, src = pc.load_unified_config(s_dir, explicit_path=config_path)
        prof_name, thresholds = pc.get_profile_thresholds(cfg, profile=profile)
        found = bool(config_path or profile or (src and src != 'defaults'))
        rv = dict(cfg.get('rail_voltages') or {})
        rv.update(((cfg.get('analysis') or {}).get('power_rails') or {}).get('voltage_overrides') or {})
        return found, prof_name, thresholds, rv
    except Exception:
        prof_name = profile or 'industrial'
        thresholds = dict(_DEFAULT_PROFILES.get(prof_name, _DEFAULT_PROFILES['industrial']))
        return bool(config_path or profile), prof_name, thresholds, {}


def _parse_num(val):
    if val is None:
        return None
    if isinstance(val, (int, float)) and not isinstance(val, bool):
        return float(val)
    s = str(val).strip()
    if not s:
        return None
    m = re.search(r'[-+]?\d+(?:\.\d+)?', s)
    return float(m.group(0)) if m else None


def _parse_voltage(val):
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    m = re.search(r'(\d+(?:\.\d+)?)\s*(mV|kV|V)\b', s, re.I)
    if m:
        num = float(m.group(1))
        unit = m.group(2).lower()
        if unit == 'mv':
            return num * 1e-3
        if unit == 'kv':
            return num * 1e3
        return num
    return _parse_num(s)


def _parse_power_w(val):
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    m = re.search(r'(\d+(?:\.\d+)?)\s*(mW|W)\b', s, re.I)
    if m:
        num = float(m.group(1))
        return num * 1e-3 if m.group(2).lower() == 'mw' else num
    return _parse_num(s)


def _parse_ohms(val):
    s = (str(val or '')).strip().replace('Ω', '').replace('ohm', '').replace('Ohm', '')
    if not s:
        return None
    m = re.match(r'^(\d+)[rR](\d*)$', s)
    if m:
        return float(m.group(1) + '.' + (m.group(2) or '0'))
    m = re.match(r'^(\d+(?:\.\d+)?)\s*([mkM]?)(?:\s|$|[^a-zA-Z])', s)
    if not m:
        return None
    mult = {'m': 1e-3, '': 1.0, 'k': 1e3, 'M': 1e6}.get(m.group(2), 1.0)
    return float(m.group(1)) * mult


def _infer_pkg_power_w(footprint, value=''):
    text = f"{footprint or ''} {value or ''}"
    for pkg, pw in _PKG_POWER_W.items():
        if re.search(r'(?<!\d)' + pkg + r'(?!\d)', text):
            return pw
    return _parse_power_w(value)


def _infer_rail_voltage(nets, rail_voltages=None):
    rv = rail_voltages or {}
    best = None
    for net in nets or []:
        if not net:
            continue
        leaf = net.rsplit('/', 1)[-1]
        if leaf.upper() in ('GND', 'AGND', 'DGND', 'PGND', 'VSS', '0V'):
            continue
        for cand in (net, leaf):
            if cand in rv and isinstance(rv[cand], (int, float)):
                v = abs(float(rv[cand]))
                best = v if best is None else max(best, v)
        m = re.search(r'(?:^|[_+])(\d+)V(\d+)?(?:$|_)', leaf, re.I)
        if m:
            v = float(f"{m.group(1)}.{m.group(2) or 0}")
            best = v if best is None else max(best, v)
        elif re.match(r'^\+?VBUS', leaf, re.I):
            best = 5.0 if best is None else max(best, 5.0)
    return best


def _is_populated_avl(val):
    s = str(val or '').strip()
    return bool(s) and s.lower() not in ('-', 'na', 'n/a', 'none', 'tbd', '~', 'null')


def _is_mlcc(ref, fp, val, comp_type=''):
    if comp_type and 'mlcc' in comp_type.lower():
        return True
    if not re.match(r'^C\d', ref or '', re.I):
        return False
    combined = f"{fp or ''} {val or ''}".lower()
    if any(k in combined for k in ('elec', 'radial', 'tantal', 'cp_', 'polymer', 'supercap')):
        return False
    return True


def check_part_derating_and_avl(records, thresholds, profile_name='industrial',
                                rail_voltages=None, enforce_avl=True):
    """Run blocking MLCC voltage derating, resistor power derating, and AVL checks.

    Returns (blockers: list[str], warnings: list[str], checked_counts: dict).
    """
    mlcc_max = float(thresholds.get('mlcc_voltage_derating_max', 0.50))
    res_max = float(thresholds.get('resistor_power_derating_max', 0.50))
    req_avl = bool(thresholds.get('require_avl_second_source', profile_name == 'industrial')) and enforce_avl

    blockers = []
    warnings = []
    counts = {'mlcc_checked': 0, 'resistor_checked': 0, 'avl_checked': 0}

    for rec in records:
        if rec.get('dnp'):
            continue
        ref = rec.get('ref', '')
        val = rec.get('value', '')
        fp = rec.get('footprint', '')
        comp_type = rec.get('comp_type', '')

        # 1. MLCC Voltage Derating Gate
        if _is_mlcc(ref, fp, val, comp_type):
            rated_v = rec.get('rated_voltage')
            if rated_v is None:
                rated_v = _parse_voltage(f"{val} {rec.get('mpn', '')}")
            rail_v = rec.get('rail_voltage')
            if rail_v is None:
                rail_v = _infer_rail_voltage(rec.get('nets'), rail_voltages)
            if rail_v is not None and rail_v > 0:
                if rated_v is None or rated_v <= 0:
                    blockers.append(
                        f"MLCC_DERATING [{ref}]: Missing rated voltage on {rail_v:.2f}V rail "
                        f"(profile '{profile_name}' requires <= {mlcc_max*100:.0f}% rated V)"
                    )
                else:
                    counts['mlcc_checked'] += 1
                    ratio = rail_v / rated_v
                    if ratio > mlcc_max + 1e-9:
                        blockers.append(
                            f"MLCC_DERATING [{ref}]: {rail_v:.2f}V / {rated_v:.2f}V = {ratio*100:.1f}% "
                            f"> {mlcc_max*100:.0f}% limit ({profile_name})"
                        )

        # 2. Resistor Power Derating Gate
        if re.match(r'^R\d', ref or '', re.I):
            p_rated = rec.get('rated_power')
            if p_rated is None:
                p_rated = _infer_pkg_power_w(fp, val)
            p_diss = rec.get('power_diss')
            if p_diss is None:
                ohms = rec.get('resistance_ohm') or _parse_ohms(val)
                i_max = rec.get('current_a')
                v_drop = rec.get('v_drop')
                if ohms and ohms > 0:
                    if i_max is not None:
                        p_diss = (i_max ** 2) * ohms
                    elif v_drop is not None:
                        p_diss = (v_drop ** 2) / ohms
            if p_diss is not None and p_diss > 0 and p_rated is not None and p_rated > 0:
                counts['resistor_checked'] += 1
                ratio = p_diss / p_rated
                if ratio > res_max + 1e-9:
                    blockers.append(
                        f"RESISTOR_POWER_DERATING [{ref}]: {p_diss*1e3:.1f}mW / {p_rated*1e3:.1f}mW = "
                        f"{ratio*100:.1f}% > {res_max*100:.0f}% limit ({profile_name})"
                    )

        # 3. AVL / Alternate_MPN Second-Source Gate (Industrial profile)
        if req_avl and _ACTIVE_CRITICAL_REF_RE.match(ref or ''):
            counts['avl_checked'] += 1
            alt = rec.get('alternate_mpn') or rec.get('avl')
            if not _is_populated_avl(alt):
                blockers.append(
                    f"MISSING_AVL [{ref} ({rec.get('mpn') or val})]: Alternate_MPN / AVL required "
                    f"on active/critical parts in '{profile_name}' profile"
                )

    return blockers, warnings, counts


def records_from_bom_csv(csv_path):
    """Parse a BOM CSV into normalized records for derating and AVL checks."""
    records = []
    with open(csv_path, 'r', encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f)
        for row in reader:
            norm = {k.strip().lower(): (v or '').strip() for k, v in row.items() if k}
            ref_raw = norm.get('reference') or norm.get('designator') or norm.get('ref') or ''
            refs = [r.strip() for r in re.split(r'[,\s]+', ref_raw) if r.strip()] or [ref_raw]
            dnp_val = (norm.get('dnp') or norm.get('mount_type') or '').lower()
            is_dnp = dnp_val in ('1', 'true', 'yes', 'dnp', 'mech')
            for r in refs:
                records.append({
                    'ref': r,
                    'value': norm.get('value') or norm.get('comment') or '',
                    'footprint': norm.get('footprint') or '',
                    'mpn': norm.get('mpn') or norm.get('manufacturer part') or '',
                    'comp_type': norm.get('type') or norm.get('category') or '',
                    'rated_voltage': _parse_voltage(
                        norm.get('rated_voltage') or norm.get('voltage_rating') or norm.get('v_rated') or norm.get('voltage')
                    ),
                    'rail_voltage': _parse_voltage(
                        norm.get('rail_voltage') or norm.get('applied_voltage') or norm.get('v_rail')
                    ),
                    'rated_power': _parse_power_w(
                        norm.get('rated_power') or norm.get('power_rating') or norm.get('p_rated')
                    ),
                    'power_diss': _parse_power_w(
                        norm.get('power_diss') or norm.get('p_diss') or norm.get('power_w') or norm.get('dissipation')
                    ),
                    'current_a': _parse_num(norm.get('current_a') or norm.get('i_max')),
                    'v_drop': _parse_voltage(norm.get('v_drop') or norm.get('voltage_drop')),
                    'alternate_mpn': norm.get('alternate_mpn') or norm.get('alt_mpn') or norm.get('second_source') or '',
                    'avl': norm.get('avl') or '',
                    'dnp': is_dnp,
                    'nets': [n.strip() for n in (norm.get('nets') or norm.get('net') or '').split(',') if n.strip()],
                })
    return records


def records_from_netlist_xml(xml_path):
    """Extract normalized component records + connected nets from a kicadxml netlist."""
    root = ET.parse(xml_path).getroot()
    ref_nets = {}
    nets_el = root.find('nets')
    if nets_el is not None:
        for n in nets_el.findall('net'):
            nname = n.get('name') or ''
            for nd in n.findall('node'):
                ref_nets.setdefault(nd.get('ref') or '', []).append(nname)

    records = []
    comps_el = root.find('components')
    if comps_el is None:
        return records
    for c in comps_el.findall('comp'):
        ref = c.get('ref') or ''
        if ref.startswith('#'):
            continue
        fields = {e.get('name'): (e.text or '').strip() for e in c.find('fields')} if c.find('fields') is not None else {}
        f_low = {k.strip().lower(): v for k, v in fields.items() if k}
        props = {p.get('name'): (p.get('value') or '') for p in c.findall('property')}
        is_dnp = 'dnp' in props or 'exclude_from_bom' in props
        fp = (c.findtext('footprint') or '').split(':')[-1]
        val = c.findtext('value') or ''
        records.append({
            'ref': ref,
            'value': val,
            'footprint': fp,
            'mpn': fields.get('MPN') or fields.get('Manufacturer Part') or '',
            'comp_type': f_low.get('type') or f_low.get('category') or '',
            'rated_voltage': _parse_voltage(
                f_low.get('rated_voltage') or f_low.get('voltage_rating') or f_low.get('v_rated') or f_low.get('voltage')
            ),
            'rail_voltage': _parse_voltage(
                f_low.get('rail_voltage') or f_low.get('applied_voltage') or f_low.get('v_rail')
            ),
            'rated_power': _parse_power_w(
                f_low.get('rated_power') or f_low.get('power_rating') or f_low.get('p_rated')
            ),
            'power_diss': _parse_power_w(
                f_low.get('power_diss') or f_low.get('p_diss') or f_low.get('power_w') or f_low.get('dissipation')
            ),
            'current_a': _parse_num(f_low.get('current_a') or f_low.get('i_max')),
            'v_drop': _parse_voltage(f_low.get('v_drop') or f_low.get('voltage_drop')),
            'alternate_mpn': fields.get('Alternate_MPN') or fields.get('Alt_MPN') or fields.get('Second_Source') or '',
            'avl': fields.get('AVL') or '',
            'dnp': is_dnp,
            'nets': ref_nets.get(ref, []),
        })
    return records

# TI device-name prefixes, only those no other maker uses with a digit after them (SN74 logic, SN65/SN75 interface,
# TXS/TXB/TXU translators, OPA, ADS, DRV, HDC, TUSB, TMUX); ISO, REF and TMP only with as many digits as TI's own
# names have, so Infineon's ISO1H811G, ADI's REF02/REF195 and TMP36 are not taken for TI parts
TI_PREFIX = (r'(?:TPSM?|LMR|LMQ|LMZ|LM|TLV|LP|BQ|UCC|LMG|CSD|TLC|TPA|TCA|INA|LMS|TPD|TS|SN(?=74|65|75)|TXS|TXB|TXU|OPA|ADS|DRV|HDC|'
             r'TUSB|TMUX|ISOW?(?=\d{3})|REF(?=\d{4})|TMP(?=\d{3}))')
NAME_RE = re.compile(r'\b(%s\d[0-9A-Z]*(?:-Q1)?)\b' % TI_PREFIX)


def _fetch(url):
    """(final URL, first 400 kB of the page) for a ti.com GET; raises urllib.error.HTTPError for an error status and
    OSError / http.client.HTTPException (IncompleteRead, InvalidURL, ...) when the request itself fails"""
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    r = urllib.request.urlopen(req, timeout=20)
    return r.geturl(), r.read(400000).decode('utf-8', 'replace')


def ti_lifecycle(name):
    url = 'https://www.ti.com/product/%s' % name
    try:
        html = _fetch(url)[1]
    except urllib.error.HTTPError as e:
        return ('SUSPECT (product page HTTP %d)' % e.code) if e.code == 404 else 'unknown (HTTP %d)' % e.code
    except (OSError, http.client.HTTPException) as e:      # URLError is an OSError
        return 'unknown (%s: %s)' % (type(e).__name__, e)
    m = re.search(r'<meta\s+name="status"\s+content="([^"]+)"', html, re.I)
    return m.group(1).upper() if m else 'unknown (no status tag on %s)' % url


MAX_TI_REQUESTS = 13   # ti.com requests per part at most, counted in ti_resolve only: up to 12 product pages
                       # (TLV75518PDRVR needs 11, TPS7A2033PDBVR 12; a SUSPECT part tries as many as fit), plus one
                       # part-details confirmation (ti_orderable_confirmed) when the page found may be another device
# two-digit output-voltage codes taken for one in a fixed-voltage order code: 0.8-3.6 V, 4.5 V, 5.0 V. Not 40, 60, 89
# and the like, which end ordinary device numbers (TPS62840, TPS54360, TPS61089)
VOLTAGE_CODES = {'%02d' % v for v in range(8, 37)} | {'45', '50'}
UNCONFIRMED = 'confirm the device'    # ends every unconfirmed lifecycle text (lifecycle_text); gate_flag fails on it


def _trims(name):
    """name cut back letter by letter from the end, longest first, never past its last digit (TPS61089RNRR ->
    TPS61089RNR ... TPS61089; TPS61230ADRRR -> ... TPS61230A, TPS61230): dropping a digit names another device, which
    only _without_voltage does, and says so"""
    digits = [m.end() for m in re.finditer(r'\d', name)]
    floor = digits[-1] if digits else len(name)
    return [name[:i] for i in range(len(name), floor - 1, -1)]


def _without_voltage(name):
    """[(name with a voltage code taken out of the middle, the code)]: TI's fixed-voltage order codes insert a
    two-digit code after the device name (TLV755+18+P+DRVR, TLV767+18+DRVR, TPS7A20+33+PDBVR, TLV1117LV+33+DCYR).
    Only a digit group followed by a letter, ending in a VOLTAGE_CODES code; the first digit group keeps at least three
    digits (TLV755, not TLV7) and a later one none or at least two (TPS7A20, TLV1117LV; not LMG3410R0)."""
    out = []
    for i, m in enumerate(re.finditer(r'\d+(?=[A-Z])', name)):
        run = m.group(0)
        if len(run) < 2 or run[-2:] not in VOLTAGE_CODES:
            continue
        left = len(run) - 2
        if (i == 0 and left < 3) or (i > 0 and left == 1):
            continue
        out.append((name[:m.end() - 2] + name[m.end():], run[-2:]))
    return out


def _q_stem(core):
    """the device part of an automotive orderable without its trailing Q1: up to the Q (temperature grade) after its
    first digit (TPS7A1633QDGNR -> TPS7A1633, TLV75533PQWDRBR -> TLV75533P, LMS3655AQRNLR -> LMS3655A), or None"""
    m = re.match(r'(%s\d[0-9A-Z]*?)Q[A-Z]' % TI_PREFIX, core)
    return m.group(1) if m else None


def ti_candidates(name):
    """[(device-name guess, why)] for a TI name that may be an orderable number, in the order tried. why is None for
    a guess that keeps the orderable's own device name (letters trimmed off the end: TPS61089RNRR -> TPS61089; a -Q1
    form of an automotive number: TPS61088QRHLRQ1 -> TPS61088-Q1), else what was dropped to make it, which may name
    another device, so a page found that way needs ti_orderable_confirmed:
    - a voltage code from the middle (TLV75518PDRVR -> TLV755P),
    - everything from the first "-", "." or "/" (LP5907MFX-3.3/NOPB -> LP5907, LP2985-33DBVR -> LP2985),
    - the automotive grade: a plain page for a ...Q1 orderable (TPS61088QRHLRQ1 -> TPS61088).
    A trailing lead-finish code (G4, E4, G3, E3: LM358DRG4 -> LM358DR ... LM358) is the same device and is cut first.
    An automotive number tries its -Q1 device pages first (TPS7A1633QDGNRQ1 -> TPS7A1633-Q1, TPS7A16-Q1), then plain
    pages of its device part only (the letters after its Q are the package). Guesses that cannot be a page (with a
    "/", ending in "-" or ".") are left out. Not capped: ti_resolve stops at MAX_TI_REQUESTS."""
    q1 = name.endswith('Q1') and not name.endswith('-Q1')
    core = name[:-2] if q1 else name
    finish = re.match(r'(.*\d.*[A-Z])[GE][34]$', core)   # TI's lead-finish suffix (LM358DRG4, TPS2051BDBVRG4): the
    if finish:                                            # same device, and ti.com lists no part-details for it
        core = finish.group(1)
    head, tail = re.match(r'([^-./]*)(.*)', core).groups()
    base, base_why = (head, ("the suffix '%s'" % tail,)) if tail and tail != '-Q1' else (core, ())
    forms = [(core, ())] + ([(base, base_why)] if base != core else [])
    forms += [(v, ("'%s' as a voltage code" % code,) + base_why) for v, code in _without_voltage(base)]
    out = {}

    def add(c, why):
        if c and '/' not in c and c[-1] not in '-.':
            out.setdefault(c, ' and '.join(why) or None)
    if q1:
        stems = [(_q_stem(f), why) for f, why in forms]
        for stem, why in stems:
            if stem:
                add(stem + '-Q1', why)
                add(_trims(stem)[-1] + '-Q1', why)
        for (stem, why), (f, _) in zip(stems, forms):
            for c in _trims(stem or f):
                add(c, why + ('the automotive grade (Q1)',))
    else:
        for f, why in forms:
            for c in _trims(f):
                add(c, why)
    return list(out.items())


def ti_orderable_confirmed(page, order):
    """True when ti.com lists the orderable number under that device page: ti.com/product/PAGE/part-details/ORDER
    answers 200 at that same URL and the page names ORDER. Checked 2026-10-30: TLV755P/TLV75518PDRVR,
    TLV767/TLV76718DRVR, TPS7A20/TPS7A2033PDBVR, TPS7A16-Q1/TPS7A1633QDGNRQ1, LP2985/LP2985-33DBVR and
    LP5907/LP5907MFX-3.3/NOPB (the "/" as is; encoded as %2F it is a 404) are 200; mismatched pairs
    (TLV755P/TPS61089RNRR, TLV767/TLV75518PDRVR, TPS7A16/TPS7A1633QDGNRQ1, LP5912/LP2985-33DBVR, ...) are a plain 404
    with no redirect. Any failure is False."""
    try:
        url, html = _fetch('https://www.ti.com/product/%s/part-details/%s' % (page, order))
    except (OSError, http.client.HTTPException):      # HTTPError (404) and URLError are OSErrors
        return False
    return url.rstrip('/').upper().endswith('/PART-DETAILS/' + order.upper()) and order.upper() in html.upper()


def ti_resolve(name):
    """(status, device page name, what was dropped to find it or None, orderable confirmed on that page). The first
    candidate with a product page wins; none -> SUSPECT. A page found by dropping something (ti_candidates) is checked
    with ti_orderable_confirmed(page, name), unless its status could not be read. This is the one place that counts
    requests: at most MAX_TI_REQUESTS, a candidate that would need a confirmation only tried while both fit."""
    last, asked = 'SUSPECT (no product page tried)', 0
    for c, why in ti_candidates(name):
        if asked + 1 + bool(why) > MAX_TI_REQUESTS:
            continue
        st = ti_lifecycle(c)
        asked += 1
        if st.startswith('SUSPECT'):
            last = st
            continue
        return st, c, why, bool(why) and not st.startswith('unknown') and ti_orderable_confirmed(c, name)
    return last, name, None, False


def lifecycle_text(name, status, page, why, confirmed=False):
    """the lifecycle column. A page found only by dropping something (why) may be another device: unless ti.com lists
    the orderable number under it (confirmed), its status gets a "?" and the text ends in UNCONFIRMED, so it does not
    pass the gate (gate_flag) whatever the status, until the device is confirmed by hand"""
    if why and confirmed:
        return '%s (as %s; ti.com lists %s under it)' % (status, page, name)
    if why:
        return '%s? (as %s, found only by dropping %s: %s)' % (status, page, why, UNCONFIRMED)
    return status + (' (as %s)' % page if page != name else '')


def gate_flag(life):
    """the flag a lifecycle text raises, or None when it passes"""
    if re.match(r'SUSPECT|NRND|OBSOLETE|LAST TIME', life):
        return 'LIFECYCLE'
    if life.endswith(UNCONFIRMED + ')'):
        return 'LIFECYCLE UNCONFIRMED'
    return None


def is_ti(name):
    return re.match(TI_PREFIX + r'\d', name) is not None


def lcsc_variants(name, region, cli):
    """orderable variants of a device name in one region, most stock first; a C-number is looked up exactly"""
    if re.match(r'^C\d+$', name):
        row = sourcing.lookup(name, region, cli)
        return [row] if row else []
    base = name[:-3] if name.upper().endswith('-Q1') else name
    q1 = name.upper().endswith('Q1')
    rows = []
    for row in sourcing.search(base, region, cli, n=30):
        part = (row.get('part') or '').upper()
        if not part.startswith(base.upper()) or 'JLCPCB' in (row.get('brand') or '').upper():
            continue
        rest = part[len(base):]
        if rest[:1].isdigit():                       # TPS61088 must not match TPS610881
            continue
        if q1 != part.endswith('Q1'):
            continue
        rows.append(row)
    return sorted(rows, key=lambda x: -x['stock'])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('names', nargs='*'); ap.add_argument('--from-text', action='store_true')
    ap.add_argument('--project', help='folder to find sourcing.json from (default: the current folder)')
    ap.add_argument('--region', choices=sorted(sourcing.REGIONS), help="override sourcing.json's region")
    ap.add_argument('--sourcing', help='explicit sourcing.json')
    ap.add_argument('--per-board', type=int, default=1, help='parts of this kind per board (sets the order need)')
    ap.add_argument('--need', type=int, help='minimum stock of the best variant, instead of the sourcing.json order need')
    ap.add_argument('--cli', default=sourcing.default_cli())
    ap.add_argument('--no-lifecycle', action='store_true')
    ap.add_argument('--bom-csv', help='BOM CSV to run blocking MLCC/resistor derating and AVL second-source gates on')
    ap.add_argument('--netlist', help='KiCad XML netlist to run blocking MLCC/resistor derating and AVL gates on')
    ap.add_argument('--config', help='Path to unified .kicad-happy.json config')
    ap.add_argument('--profile', choices=('prototype', 'industrial'), help='Override active profile from config')
    a = ap.parse_args()
    names = list(a.names)
    if a.from_text:
        names += NAME_RE.findall(sys.stdin.read())
    names = list(dict.fromkeys(n.upper() for n in names))
    if not names and not a.bom_csv and not a.netlist:
        sys.exit('no part names, --bom-csv, or --netlist given')

    bad = 0
    if a.bom_csv or a.netlist:
        search_dir = a.project or os.path.dirname(os.path.abspath(a.bom_csv or a.netlist))
        _, prof_name, thresholds, rv = load_profile_gate_config(search_dir, a.config, a.profile)
        recs = records_from_bom_csv(a.bom_csv) if a.bom_csv else records_from_netlist_xml(a.netlist)
        blockers, warnings, counts = check_part_derating_and_avl(
            recs, thresholds, profile_name=prof_name, rail_voltages=rv, enforce_avl=True
        )
        print(f"Derating & AVL Gate (profile={prof_name}): "
              f"{counts['mlcc_checked']} MLCCs, {counts['resistor_checked']} resistors, "
              f"{counts['avl_checked']} active/critical AVL checks")
        for w in warnings:
            print(f"  [WARN] {w}")
        for b in blockers:
            print(f"  [FAIL] {b}")
        bad += len(blockers)
        if not names:
            sys.exit(1 if bad else 0)

    try:
        ctx = sourcing.resolve(a.project, a.region, a.sourcing)
    except sourcing.SourcingError as e:
        sys.exit('part_gate: %s' % e)
    print(sourcing.header(ctx))
    for n in ctx['notes'][1:]:
        print('  note: ' + n)
    reg = ctx['region']
    for n in names:
        order, policy, _ = sourcing.need_for(ctx, a.per_board, n if re.match(r'^C\d+$', n) else None)
        need = a.need if a.need is not None else max(order, policy)
        if re.match(r'^C\d+$', n):
            life = 'check by hand (LCSC number: read the MPN below)'
        elif not is_ti(n):
            life = 'check by hand (not a TI part number)'
        elif a.no_lifecycle:
            life = '-'
        else:
            life = lifecycle_text(n, *ti_resolve(n))
        try:
            rows = lcsc_variants(n, reg, a.cli)
            err = None
        except sourcing.SourcingError as e:
            rows, err = [], str(e)
        best = rows[0]['stock'] if rows else 0
        flags = [f for f in (gate_flag(life),) if f]
        if best < need:
            flags.append('STOCK %d < %d in %s' % (best, need, reg))
        other = ''
        if best < need and not err:
            try:
                alt = lcsc_variants(n, sourcing.other(reg), a.cli)
            except sourcing.SourcingError:
                alt = []
            if alt and alt[0]['stock']:
                other = '   [%s has %s - does not count: %s buys from %s]' % (
                    sourcing.other(reg), '{:,}'.format(alt[0]['stock']), ctx['assembler'], reg)
        bad += bool(flags)
        print('%-14s lifecycle %-28s LCSC %s: %s%s%s' % (
            n, life, reg, '%s in stock (best variant), %d variants' % ('{:,}'.format(best), len(rows)) if rows else
            ('search failed: %s' % err if err else 'no orderable variant found'),
            '   <-- ' + ', '.join(flags) if flags else '', other))
        for r in rows[:6]:
            print('    %-11s %-22s %8s  %-9s %-16s %s %s' % (r['lcsc'], r['part'], '{:,}'.format(r['stock']), r['type'], r['package'],
                                                       r['price'], r['currency']))
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
