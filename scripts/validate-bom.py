#!/usr/bin/env python3
"""Diff a sourced BOM against the circuit that was actually built.

The BOM is the design's most-copied artifact and the least-checked one: nothing
downstream re-derives a BOM cell, so a wrong value in it propagates silently
through architecture, coding and ERC. In one measured run nine separate
BOM-vs-code drifts reached a gate — a symbol field, a capacitance that was wrong
by 30x, a package variant, a resistor value, and a row whose value was defined by
a prose note pointing at another row. Each cost a narrow re-spawn to repair.

This compares, per reference designator: value, footprint, symbol, and the
package column against the footprint's actual body variant. It is deterministic
and costs no model tokens.

Usage:
    validate-bom.py <bom.csv> --circuit circuits/<name>      # build and compare
    validate-bom.py <bom.csv> --netlist outputs/<name>.net   # compare to export
    validate-bom.py <bom.csv> --circuit circuits/<name> --strict   # notes are errors

Exit codes:
    0 — BOM and circuit agree
    1 — one or more mismatches
    2 — usage error / could not build the circuit

CSV columns (header row required; order irrelevant; extras ignored):
    refdes    required. One row may cover several parts: "R1,R2" or a range
              "C10-C29" or a mix. Every part in the circuit must be covered
              exactly once.
    value     required. Compared numerically where it parses as an R/C/L value
              ("100nF" == "0.1uF" == "100 nF"), else compared as text.
    footprint optional but strongly recommended. Compared exactly, as written in
              the circuit ("Library:Name").
    symbol    optional. Compared exactly ("Library:Name").
    package   optional. Checked against the footprint for body-variant agreement
              (see PACKAGE_BODY) — this is the check that catches a 208-mil part
              on a 150-mil land pattern.
    mpn, lcsc, tier, stock, notes — carried, not validated.
"""
from __future__ import annotations

import argparse
import csv
import os
import pathlib
import re
import sys

# --- package -> required footprint-name fragments -----------------------------
# Only packages whose NAME does not already appear verbatim in the KiCad
# footprint need an entry. The point of this table is body variants: parts that
# share a pin count and pitch but not a body, which is exactly the class that
# pad-count checking cannot see.
PACKAGE_BODY = {
    "soic-8": ["3.9x4.9"],            # 150 mil narrow body
    "soic-8-150mil": ["3.9x4.9"],
    "soic-8-208mil": ["5.3x5.3"],     # wide body — NOT interchangeable
    "soic-8-wide": ["5.3x5.3"],
    "soic-16-150mil": ["3.9x9.9"],
    "soic-16-300mil": ["7.5x10.3"],
    "tsot-26": ["TSOT-23-6", "TSOT-26"],
    "tsot-23-6": ["TSOT-23-6", "TSOT-26"],
    "sot-23-5": ["SOT-23-5"],
    "sot-23-6": ["SOT-23-6"],
    "msop-8": ["MSOP-8"],
    "vssop-8": ["VSSOP-8"],
}

# Packages that are ambiguous on their own: the BOM must say which body.
AMBIGUOUS = {
    "soic-8": "bare 'SOIC-8' is ambiguous — say 150mil or 208mil",
    "soic-16": "bare 'SOIC-16' is ambiguous — say 150mil or 300mil",
    "sod": "bare 'SOD' is ambiguous — give the full SOD-nnn",
}

_SUFFIX = {
    "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "m": 1e-3,
    "": 1.0, "k": 1e3, "K": 1e3, "meg": 1e6, "M": 1e6, "g": 1e9, "G": 1e9,
}
_VALUE_RE = re.compile(
    r"^\s*([0-9]*\.?[0-9]+)\s*(meg|[pnuµmkKMgG]?)\s*(?:[FfHhΩR]|ohm|ohms)?\s*$"
)


def parse_value(text):
    """Return a float in base units, or None if this is not an R/C/L value.

    Handles '100nF', '0.1uF', '909k', '4.7', '22pF', '3.3uH', '1M'. Also the
    R-notation KiCad and JLC both use ('4k7', '1R0', '0R33').
    """
    if text is None:
        return None
    s = str(text).strip()
    if not s:
        return None
    # R-notation: digit + multiplier letter + digits ('4k7' == 4700)
    m = re.match(r"^\s*([0-9]+)([pnuµmkKMRrG])([0-9]+)\s*$", s)
    if m:
        whole, suf, frac = m.groups()
        if suf in ("R", "r"):
            return float(f"{whole}.{frac}")
        mult = _SUFFIX.get(suf if suf not in ("K",) else "k")
        if mult:
            return float(f"{whole}.{frac}") * mult
    m = _VALUE_RE.match(s)
    if not m:
        return None
    num, suf = m.group(1), m.group(2)
    mult = _SUFFIX.get(suf if suf != "meg" else "meg")
    if mult is None:
        return None
    try:
        return float(num) * mult
    except ValueError:
        return None


def values_agree(bom_val, ckt_val):
    """True when two value strings mean the same thing."""
    if bom_val is None or ckt_val is None:
        return bom_val == ckt_val
    a, b = str(bom_val).strip(), str(ckt_val).strip()
    if a == b:
        return True
    fa, fb = parse_value(a), parse_value(b)
    if fa is not None and fb is not None:
        if fa == fb:
            return True
        # 0.5% tolerance absorbs 4.7k vs 4700 rounding, not 200pF vs 220pF
        return abs(fa - fb) <= 0.005 * max(abs(fa), abs(fb))
    return a.casefold() == b.casefold()


def expand_refdes(field):
    """'R1,R2 C10-C13' -> ['R1','R2','C10','C11','C12','C13'].

    Ranges must share a prefix. A bare token passes through unchanged.
    """
    out = []
    for tok in re.split(r"[,\s;]+", str(field or "").strip()):
        if not tok:
            continue
        m = re.match(r"^([A-Za-z_]+)(\d+)\s*[-–]\s*(?:([A-Za-z_]+))?(\d+)$", tok)
        if m:
            pre, lo, pre2, hi = m.groups()
            if pre2 and pre2 != pre:
                out.append(tok)           # not a range we understand — keep literal
                continue
            lo, hi = int(lo), int(hi)
            if hi < lo or hi - lo > 999:
                out.append(tok)
                continue
            out.extend(f"{pre}{i}" for i in range(lo, hi + 1))
        else:
            out.append(tok)
    return out


def norm_lib(name):
    """'/usr/share/kicad/symbols/Device.kicad_sym' -> 'Device'.

    SKiDL reports a library as a full path for system libraries and as a bare name
    for project-local ones. A BOM writes the bare name either way, so both sides get
    normalised before comparison.
    """
    s = str(name or "").strip()
    if not s:
        return ""
    s = s.replace("\\", "/").rsplit("/", 1)[-1]
    for ext in (".kicad_sym", ".lib"):
        if s.endswith(ext):
            s = s[: -len(ext)]
    return s


def symbols_agree(bom_sym, ckt_sym):
    """Compare 'Lib:Name' pairs with the library normalised on both sides."""
    if not bom_sym or not ckt_sym:
        return True
    def split(s):
        lib, _, nm = str(s).rpartition(":")
        return norm_lib(lib), nm.strip()
    return split(bom_sym) == split(ckt_sym)


def package_check(package, footprint):
    """Return (ok, message). Empty package or footprint -> skipped."""
    if not package or not footprint:
        return True, ""
    key = str(package).strip().casefold().replace(" ", "").replace("_", "-")
    fp = str(footprint).split(":", 1)[-1]
    fp_cf = fp.casefold()

    for amb, why in AMBIGUOUS.items():
        if key == amb:
            return False, why

    if key in PACKAGE_BODY:
        frags = PACKAGE_BODY[key]
        if any(f.casefold() in fp_cf for f in frags):
            return True, ""
        return False, (
            f"package '{package}' expects footprint containing "
            f"{' or '.join(repr(f) for f in frags)}, got '{fp}'"
        )

    # Same package family, different body code -> definite mismatch.
    # 'SOD-523' against a footprint carrying 'SOD-923' is not a judgement call:
    # both name the same family, so the numbers have to agree. This is the check
    # that pad-count validation structurally cannot make.
    fam_re = re.compile(r"([A-Za-z]{2,6})-?(\d{1,4})")
    fp_fams = {}
    for m in fam_re.finditer(fp):
        fp_fams.setdefault(m.group(1).casefold(), set()).add(m.group(2))
    for m in fam_re.finditer(str(package)):
        fam, code = m.group(1).casefold(), m.group(2)
        if fam in fp_fams and code not in fp_fams[fam]:
            other = ", ".join(sorted(fp_fams[fam]))
            return False, (
                f"package '{package}' says {fam.upper()}-{code} but footprint "
                f"'{fp}' is {fam.upper()}-{other}"
            )

    # Default: the package name itself should appear in the footprint name.
    # Normalise 0402/0603-style and SOD-523/SOT-23 style separators.
    plain = key.replace("-", "")
    if plain and plain in fp_cf.replace("-", "").replace("_", ""):
        return True, ""
    return None, f"package '{package}' not evident in footprint '{fp}' — confirm by hand"


# --- circuit readers -----------------------------------------------------------

def parts_from_netlist(path):
    """{refdes: {value, footprint}} parsed from a KiCad netlist."""
    text = pathlib.Path(path).read_text()
    out = {}
    for blk in re.finditer(r"\(comp\s+\(ref\s+\"([^\"]+)\"\)(.*?)(?=\(comp\s+\(ref|\Z)",
                           text, re.S):
        ref, body = blk.group(1), blk.group(2)
        val = re.search(r"\(value\s+\"([^\"]*)\"\)", body)
        fp = re.search(r"\(footprint\s+\"([^\"]*)\"\)", body)
        lib = re.search(r"\(libsource\s+\(lib\s+\"([^\"]*)\"\)\s*\(part\s+\"([^\"]*)\"\)", body)
        out[ref] = {
            "value": val.group(1) if val else None,
            "footprint": fp.group(1) if fp else None,
            "symbol": f"{lib.group(1)}:{lib.group(2)}" if lib else None,
        }
    return out


def parts_from_circuit(pkg_dir):
    """Build the SKiDL circuit and return {refdes: {value, footprint, symbol}}."""
    pkg_dir = pathlib.Path(pkg_dir).resolve()
    project_root = pkg_dir.parent.parent if pkg_dir.parent.name == "circuits" else pathlib.Path.cwd()
    sys.path.insert(0, str(project_root))
    os.chdir(project_root)
    modname = f"circuits.{pkg_dir.name}.__main__" if pkg_dir.is_dir() else None
    if modname is None:
        raise SystemExit("--circuit expects the package directory, e.g. circuits/my_board")
    import builtins
    import importlib
    import skidl  # noqa: F401  — importing it is what injects default_circuit

    mod = importlib.import_module(modname)
    if hasattr(mod, "build"):
        mod.build()
        if hasattr(mod, "_stabilize_tags"):
            mod._stabilize_tags()

    # SKiDL puts `default_circuit` in builtins rather than exporting it from the
    # package, so `from skidl import default_circuit` raises ImportError.
    ckt = getattr(builtins, "default_circuit", None) or getattr(skidl, "default_circuit", None)
    if ckt is None:
        raise RuntimeError("could not find SKiDL's default_circuit after building")
    out = {}
    for p in ckt.parts:
        lib = getattr(p, "lib", None)
        libname = getattr(lib, "filename", None) or getattr(lib, "name", None) or ""
        out[p.ref] = {
            "value": str(getattr(p, "value", "") or ""),
            "footprint": str(getattr(p, "footprint", "") or ""),
            "symbol": f"{norm_lib(libname)}:{p.name}" if libname else str(p.name),
        }
    return out


# --- main ----------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="Diff a sourced BOM against the built circuit")
    ap.add_argument("bom", help="BOM .csv")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--circuit", help="circuits/<name> package dir (builds it)")
    src.add_argument("--netlist", help="an exported .net to compare against")
    ap.add_argument("--strict", action="store_true",
                    help="treat 'confirm by hand' notes as errors")
    args = ap.parse_args()

    bom_path = pathlib.Path(args.bom)
    if not bom_path.exists():
        print(f"Error: BOM '{bom_path}' not found")
        return 2

    try:
        ckt = (parts_from_netlist(args.netlist) if args.netlist
               else parts_from_circuit(args.circuit))
    except SystemExit:
        raise
    except Exception as e:                                   # noqa: BLE001
        print(f"Error: could not read the circuit — {type(e).__name__}: {e}")
        return 2

    if not ckt:
        print("Error: the circuit has no parts — nothing to compare")
        return 2

    with bom_path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        print(f"Error: '{bom_path}' has no data rows")
        return 2
    cols = {c.strip().casefold(): c for c in rows[0].keys()}
    if "refdes" not in cols:
        print(f"Error: '{bom_path}' has no 'refdes' column (found: {', '.join(rows[0].keys())})")
        return 2

    def cell(row, name):
        key = cols.get(name)
        return (row.get(key) or "").strip() if key else ""

    errors, notes = [], []
    seen = {}

    for n, row in enumerate(rows, 2):           # line 1 is the header
        refs = expand_refdes(cell(row, "refdes"))
        if not refs:
            continue
        for ref in refs:
            if ref in seen:
                errors.append(f"{ref}: listed twice in the BOM (rows {seen[ref]} and {n})")
                continue
            seen[ref] = n
            if ref not in ckt:
                errors.append(f"{ref}: in the BOM (row {n}) but NOT in the circuit")
                continue
            actual = ckt[ref]

            want = cell(row, "value")
            if want and not values_agree(want, actual["value"]):
                errors.append(
                    f"{ref}: value — BOM '{want}' vs circuit '{actual['value']}' (row {n})")

            want_fp = cell(row, "footprint")
            if want_fp and actual["footprint"] and want_fp != actual["footprint"]:
                errors.append(
                    f"{ref}: footprint — BOM '{want_fp}' vs circuit "
                    f"'{actual['footprint']}' (row {n})")

            want_sym = cell(row, "symbol")
            if want_sym and actual.get("symbol") and not symbols_agree(want_sym, actual["symbol"]):
                errors.append(
                    f"{ref}: symbol — BOM '{want_sym}' vs circuit "
                    f"'{actual['symbol']}' (row {n})")

            ok, msg = package_check(cell(row, "package"),
                                    want_fp or actual["footprint"])
            if ok is False:
                errors.append(f"{ref}: {msg} (row {n})")
            elif ok is None:
                notes.append(f"{ref}: {msg} (row {n})")

    for ref in sorted(ckt):
        if ref not in seen:
            errors.append(f"{ref}: in the circuit but NOT in the BOM")

    if args.strict:
        errors.extend(notes)
        notes = []

    if notes:
        print(f"{len(notes)} package note(s) — not failures, confirm by hand:")
        for m in notes:
            print(f"  ? {m}")

    if errors:
        print(f"\nBOM VALIDATION FAILED — {len(errors)} mismatch(es) "
              f"({len(seen)} refdes in BOM, {len(ckt)} parts in circuit):")
        for m in errors:
            print(f"  ✗ {m}")
        return 1

    print(f"✓ BOM agrees with the circuit ({len(ckt)} parts, "
          f"{len(rows)} BOM rows, {len(notes)} note(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
