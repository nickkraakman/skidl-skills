#!/usr/bin/env python3
"""Download datasheet PDFs in parallel, keeping only files that really are PDFs.

    fetch-datasheet.py LP5907MFX-3.0=https://www.ti.com/lit/ds/symlink/lp5907.pdf \\
                       CAT24C128WI-GT3=https://www.lcsc.com/datasheet/...pdf
    fetch-datasheet.py --dest datasheets MPN=URL ...

Why this exists: in the measured run, five "PDFs" in datasheets/ were HTML — a vendor
404 page, a product page, an anti-bot page — saved under a .pdf name. The librarian
spent turns discovering that, then could not delete them (datasheets/ is protected)
and fell back to side names like `_real.pdf` and `_try2.pdf`.

So this never writes an unvalidated file into the destination:
  * each URL is downloaded to memory and checked for the `%PDF-` signature;
  * a real PDF is then checked to be the RIGHT part (partdoc.py): the MPN's part
    number must dominate its family's mentions in the first pages — the run's
    "AD9235" PDF was a valid file containing the AD9238 datasheet;
  * an HTML response is scanned for a direct link to a PDF (distributor product pages
    usually carry one) and that link is tried once — the second of the two attempts
    the librarian's budget allows per part;
  * a valid existing <MPN>.pdf is never overwritten; an existing file that is NOT a
    PDF is replaced by a valid one, because it holds nothing worth protecting.

Output: one line per part — OK / SKIP / FAIL with the reason. Exit 1 if any failed.
A failed PDF is not a failed part: write the summary from other sources and say so.
"""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import partdoc                                   # noqa: E402  (shared wrong-part check)

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
MAX_BYTES = 60 * 1024 * 1024


def safe_name(mpn: str) -> str:
    return re.sub(r"[^A-Za-z0-9._+-]", "_", mpn)


def is_pdf(data: bytes) -> bool:
    return data[:1024].lstrip().startswith(b"%PDF-")


def get(url: str) -> tuple[bytes, str]:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,*/*"})
    with urllib.request.urlopen(req, timeout=45) as r:
        data = r.read(MAX_BYTES + 1)
        return data, r.geturl()


def pdf_links(html: bytes, base: str) -> list[str]:
    """Absolute URLs in an HTML page that look like direct PDF/datasheet links."""
    text = html.decode("utf-8", errors="replace")
    found = []
    for m in re.finditer(r"""(?:href|src|data-url)\s*=\s*["']([^"']+)["']|(https?://[^\s"'<>]+\.pdf)""",
                         text, re.I):
        u = (m.group(1) or m.group(2) or "").replace("&amp;", "&")
        if u and (u.lower().split("?")[0].endswith(".pdf") or "datasheet" in u.lower()
                  and ".pdf" in u.lower()):
            found.append(urllib.parse.urljoin(base, u))
    return list(dict.fromkeys(found))


def fetch(job: tuple[str, str, Path]) -> str:
    mpn, url, dest_dir = job
    out = dest_dir / f"{safe_name(mpn)}.pdf"
    if out.exists() and is_pdf(out.read_bytes()[:1024]):
        return f"SKIP  {mpn}: {out} already exists and is a valid PDF"

    tried = []
    for attempt in range(2):
        try:
            data, final = get(url)
        except Exception as e:
            tried.append(f"{url} -> {e}")
            break
        if len(data) > MAX_BYTES:
            tried.append(f"{url} -> larger than {MAX_BYTES >> 20} MB")
            break
        if is_pdf(data):
            # A real PDF can still be the wrong part (the run's AD9235 slot held the
            # AD9238 sheet). Check before it lands in dest.
            with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
                tmp.write(data)
                tmp.flush()
                verdict, why = partdoc.check(tmp.name, mpn)
            if verdict == "wrong":
                tried.append(f"{url} -> a PDF, but the wrong part? {why}")
                break
            replaced = out.exists()
            out.write_bytes(data)
            note = " (replaced an invalid non-PDF file)" if replaced else ""
            check = "" if verdict == "ok" else f" [part not verified: {why}]"
            return f"OK    {mpn}: {out} ({len(data) // 1024} KB){note}{check}"
        kind = "HTML page" if b"<html" in data[:4096].lower() or b"<!doctype" in data[:4096].lower() else "not a PDF"
        tried.append(f"{url} -> {kind}")
        links = pdf_links(data, final) if kind == "HTML page" else []
        if attempt == 0 and links:
            url = links[0]                    # one follow-up: the page's own PDF link
            continue
        break
    return f"FAIL  {mpn}: " + "; ".join(tried) + " — nothing written"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("jobs", nargs="+", metavar="MPN=URL")
    ap.add_argument("--dest", default="datasheets", help="directory (default: datasheets)")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    dest = Path(args.dest)
    dest.mkdir(parents=True, exist_ok=True)
    jobs = []
    for j in args.jobs:
        mpn, sep, url = j.partition("=")
        if not sep or not url.startswith(("http://", "https://")):
            ap.error(f"expected MPN=URL, got {j!r}")
        jobs.append((mpn.strip(), url.strip(), dest))

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        lines = list(pool.map(fetch, jobs))
    for line in lines:
        print(line)
    return 1 if any(l.startswith("FAIL") for l in lines) else 0


if __name__ == "__main__":
    sys.exit(main())
