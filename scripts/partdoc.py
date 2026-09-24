"""Shared check: is this PDF actually the datasheet for this MPN?

Imported by fetch-datasheet.py (reject a wrong-part download before it lands in
datasheets/) and part-cache.py (never spread one across projects).

A file can be a perfectly valid PDF and still be the wrong part. In the measured run
`AD9235BCPZ-40.pdf` was the AD9238 datasheet. "Does it mention AD9235?" would have
passed it — the AD9238 sheet names the AD9235 once, in its related-parts list. What
separates them is DOMINANCE among same-family part numbers in the first pages:

    wrong file:  AD9238 x17, AD9235 x1        right file:  AD9235 x13, AD9214 x1

Verdicts: "ok" (the PDF title names the part, or it holds its own in the counts),
"wrong" (target absent, or another family member out-mentions it at least DOMINANCE
times over — a near-tie is a combined datasheet like AD8065/AD8066, not a wrong file),
or "unverified" (image-only PDF with no extractable text, or an MPN with no numeric
stem). Only "wrong" should block anything.
"""
from __future__ import annotations

import re
import subprocess
from collections import Counter
from pathlib import Path

PAGES = 3
DOMINANCE = 3      # another part must out-mention the target this many times to be "wrong"


def mpn_stem(mpn: str) -> tuple[str, re.Pattern] | None:
    """('AD9235', family pattern AD\\d{4}) for 'AD9235BCPZ-40'; None if no stem."""
    m = re.match(r"([A-Za-z]{1,6})(\d+)", mpn.strip())
    if not m or len(m.group(0)) < 3:
        return None
    letters, digits = m.groups()
    family = re.compile(rf"\b{re.escape(letters)}\d{{{len(digits)}}}", re.I)
    return m.group(0).upper(), family


def _run(cmd: list[str]) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def pdf_text(path: str | Path, pages: int = PAGES) -> tuple[str, str]:
    """(Title metadata, body text of the first `pages` pages); '' where unavailable.

    Kept separate on purpose: the full `pdfinfo` dump is several hundred characters of
    metadata, which would mask an image-only PDF as "has text".
    """
    title = next((l.split(":", 1)[1].strip() for l in _run(["pdfinfo", str(path)]).splitlines()
                  if l.startswith("Title:")), "")
    body = _run(["pdftotext", "-l", str(pages), str(path), "-"])
    return title, body


def check(path: str | Path, mpn: str) -> tuple[str, str]:
    """(verdict, explanation) for whether `path` documents `mpn`."""
    stem = mpn_stem(mpn)
    if stem is None:
        return "unverified", f"no numeric part stem in {mpn!r} to check against"
    target, family = stem
    title, body = pdf_text(path)
    if len(body.strip()) < 200:
        return "unverified", "no extractable text (image-only or scanned PDF)"
    if target in title.upper():
        return "ok", f"title names {target}"
    counts = Counter(m.group(0).upper() for m in family.finditer(title + "\n" + body))
    mine = counts.get(target, 0)
    top, top_n = counts.most_common(1)[0] if counts else ("", 0)
    if mine == 0:
        return "wrong", f"never mentions {target} in its first {PAGES} pages"
    # Combined datasheets are common (AD8065/AD8066: 13x vs 12x) and a near-tie is
    # normal. Only a lopsided count means the file is about a different part — the
    # run's wrong file was AD9238 26x vs AD9235 1x.
    if top != target and top_n >= DOMINANCE * mine:
        return "wrong", f"mostly about {top} ({top_n}x) — {target} appears {mine}x"
    return "ok", f"{target} x{mine}"
