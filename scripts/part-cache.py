#!/usr/bin/env python3
"""Cross-project cache of datasheet work, keyed by MPN.

    part-cache.py get AD9235BCPZ-40 THS4551IRGTR      # restore into datasheets/ (+ symbols/)
    part-cache.py put AD9235BCPZ-40 THS4551IRGTR      # publish after writing summaries
    part-cache.py put GW1NR-LV9QN88PC6/I5 --symbol-lib symbols/dual_adc_usb.kicad_sym \\
                      --symbol GW1NR-LV9QN88PC6-I5    # also cache a generated symbol
    part-cache.py list

The datasheet phase was the longest in the measured run (82 min over 3 runs), and most
of what it produced — a summary, a verified PDF, a generated KiCad symbol for a part
the stock libraries lack — is a property of the PART, not the design. The third
dual-ADC design in one tree re-derived the AD9235, FX2LP and THS4551 from scratch.

Per MPN the cache holds: <MPN>_SUMMARY.md, <MPN>.pdf (only if it is a real PDF of the
right part — see partdoc.py; a cache would otherwise spread one bad download to every
later project), and
optionally <MPN>.kicad_sym (one symbol, extracted from a project library).

`get` never overwrites a file already in the project. A restored summary is a starting
point with provenance (source project, date) — the librarian still checks it against
this design's use of the part.

OFF SWITCH. The cache does nothing — neither reads nor writes — when:
  * pipeline_state.json has "use_cache": false  (the driver sets this for a
    blank-slate run, e.g. when evaluating the pipeline itself), or
  * the environment has SKIDL_CACHE=off.
Location: $SKIDL_CACHE_DIR, default ~/.cache/skidl-skills/parts.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import partdoc                                   # noqa: E402  (shared wrong-part check)


def cache_root() -> Path:
    return Path(os.environ.get("SKIDL_CACHE_DIR") or
                Path.home() / ".cache" / "skidl-skills" / "parts")


def disabled_reason() -> str | None:
    if os.environ.get("SKIDL_CACHE", "").lower() in ("off", "0", "false", "no"):
        return "SKIDL_CACHE=off"
    try:
        if json.loads(Path("pipeline_state.json").read_text()).get("use_cache") is False:
            return 'pipeline_state.json "use_cache": false (blank-slate run)'
    except (OSError, json.JSONDecodeError):
        pass
    return None


def key(mpn: str) -> str:
    return re.sub(r"[^A-Za-z0-9._+-]", "_", mpn)


def is_pdf(p: Path) -> bool:
    try:
        with p.open("rb") as f:
            return f.read(1024).lstrip().startswith(b"%PDF-")
    except OSError:
        return False


# ---- KiCad symbol extraction -------------------------------------------------------

def top_level_symbols(text: str) -> dict[str, str]:
    """name -> full `(symbol "name" ...)` block, for symbols directly under the lib."""
    out, depth, i, n = {}, 0, 0, len(text)
    while i < n:
        c = text[i]
        if c == '"':                                  # skip quoted strings
            i += 1
            while i < n and text[i] != '"':
                i += 2 if text[i] == "\\" else 1
        elif c == "(":
            if depth == 1 and text.startswith("(symbol ", i):
                start, d, j = i, 0, i
                while j < n:
                    if text[j] == '"':
                        j += 1
                        while j < n and text[j] != '"':
                            j += 2 if text[j] == "\\" else 1
                    elif text[j] == "(":
                        d += 1
                    elif text[j] == ")":
                        d -= 1
                        if d == 0:
                            break
                    j += 1
                block = text[start:j + 1]
                m = re.match(r'\(symbol "([^"]+)"', block)
                if m:
                    out[m.group(1)] = block
                i = j
            depth += 1
        elif c == ")":
            depth -= 1
        i += 1
    return out


def standalone_lib(block: str) -> str:
    return ('(kicad_symbol_lib\n  (version 20241209)\n  (generator "skidl-skills-part-cache")\n  '
            + block + "\n)\n")


# ---- commands ----------------------------------------------------------------------

def cmd_get(mpns: list[str], dest: Path, sym_dest: Path) -> int:
    root, misses = cache_root(), 0
    for mpn in mpns:
        d = root / key(mpn)
        if not d.is_dir():
            print(f"MISS  {mpn}")
            misses += 1
            continue
        meta = json.loads((d / "meta.json").read_text()) if (d / "meta.json").is_file() else {}
        got = []
        for f in sorted(d.iterdir()):
            if f.name == "meta.json":
                continue
            target = (sym_dest if f.suffix == ".kicad_sym" else dest) / f.name
            if target.exists():
                got.append(f"{f.name} (already present, kept)")
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, target)
            got.append(str(target))
        src = meta.get("source_project", "?")
        when = meta.get("updated", "?")[:10]
        print(f"HIT   {mpn}  [from {src}, {when}]: " + ", ".join(got))
    return 1 if misses else 0


def cmd_put(mpns: list[str], src: Path, symbol_lib: str | None, symbol: str | None) -> int:
    if symbol and len(mpns) != 1:
        sys.exit("--symbol names one symbol, so give exactly one MPN with it")
    blocks = top_level_symbols(Path(symbol_lib).read_text()) if symbol_lib else {}
    root, problems = cache_root(), 0
    for mpn in mpns:
        k, d = key(mpn), cache_root() / key(mpn)
        stored = []
        summary = src / f"{k}_SUMMARY.md"
        pdf = src / f"{k}.pdf"
        if not summary.is_file():
            print(f"SKIP  {mpn}: no {summary} — cache only finished work")
            problems += 1
            continue
        d.mkdir(parents=True, exist_ok=True)
        shutil.copy2(summary, d / summary.name)
        stored.append(summary.name)
        if pdf.is_file():
            verdict, why = partdoc.check(pdf, mpn) if is_pdf(pdf) else ("bad", "")
            if verdict == "bad":
                stored.append(f"({pdf.name} is not a real PDF — not cached)")
            elif verdict == "wrong":
                stored.append(f"({pdf.name} looks like the WRONG PART: {why} — not cached)")
                problems += 1
            else:
                shutil.copy2(pdf, d / pdf.name)
                stored.append(pdf.name + ("" if verdict == "ok" else " [part unverified]"))
        if symbol:
            if symbol not in blocks:
                print(f"WARN  {mpn}: symbol {symbol!r} not in {symbol_lib}; have {sorted(blocks)[:6]}")
                problems += 1
            else:
                (d / f"{k}.kicad_sym").write_text(standalone_lib(blocks[symbol]))
                stored.append(f"{k}.kicad_sym ({symbol})")
        meta = {"mpn": mpn, "source_project": str(Path.cwd()),
                "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "symbol": symbol}
        (d / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
        print(f"PUT   {mpn}: " + ", ".join(stored))
    print(f"(cache: {root})")
    return 1 if problems else 0


def cmd_list() -> int:
    root = cache_root()
    entries = sorted(p for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    for d in entries:
        files = sorted(f.name for f in d.iterdir() if f.name != "meta.json")
        print(f"{d.name:32} {', '.join(files)}")
    print(f"{len(entries)} part(s) in {root}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("get", help="restore cached parts into the project")
    g.add_argument("mpns", nargs="+")
    g.add_argument("--dest", default="datasheets")
    g.add_argument("--symbols-dest", default="symbols")
    p = sub.add_parser("put", help="publish finished parts to the cache")
    p.add_argument("mpns", nargs="+")
    p.add_argument("--src", default="datasheets")
    p.add_argument("--symbol-lib", help="project .kicad_sym to extract a symbol from")
    p.add_argument("--symbol", help="symbol name inside --symbol-lib (one MPN only)")
    sub.add_parser("list", help="show cached parts")
    args = ap.parse_args()

    if args.cmd == "list":
        return cmd_list()
    reason = disabled_reason()
    if reason:
        print(f"cache disabled — {reason}; nothing read or written")
        return 0
    if args.cmd == "get":
        return cmd_get(args.mpns, Path(args.dest), Path(args.symbols_dest))
    return cmd_put(args.mpns, Path(args.src), args.symbol_lib, args.symbol)


if __name__ == "__main__":
    sys.exit(main())
