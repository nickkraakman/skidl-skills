---
description: Environment setup — Python, KiCad, how to run SKiDL circuits
alwaysApply: true
---

# Environment

- Python: 3.10+ in `.venv/` (activate with `source .venv/bin/activate` or `.venv\Scripts\activate` on Windows)
- SKiDL: 2.x (`pip install skidl`)
- Output directory: `outputs/` (netlists, BOMs, XMLs)
- Datasheets: `datasheets/<MPN>.pdf`

## Running Circuits

Run from the project root. `$PWD/symbols` holds symbols generated for parts the KiCad
libraries lack (`⚠️ SYMBOL NEEDED` at sourcing); leaving it off the path makes those
parts fail to load.

Monolithic (single-file):
```bash
KICAD9_SYMBOL_DIR="$KICAD_SYMBOL_DIR:$PWD/symbols" .venv/bin/python circuits/<name>.py
```

Modular (package) — **as a module**. The blocks use relative imports, so running
`circuits/<name>/__main__.py` as a file fails with "attempted relative import with no
known parent package":
```bash
KICAD9_SYMBOL_DIR="$KICAD_SYMBOL_DIR:$PWD/symbols" .venv/bin/python -m circuits.<name>
```

## KiCad Paths

Set `KICAD_SYMBOL_DIR` (or `KICAD9_SYMBOL_DIR`) before running circuits. Platform defaults:

| Platform | Typical path |
|---|---|
| macOS | `/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols` |
| Linux | `/usr/share/kicad/symbols` |
| Windows | `C:\Program Files\KiCad\9.0\share\kicad\symbols` |

The footprint equivalent is `KICAD9_FOOTPRINT_DIR` (replace `symbols` with `footprints` in the paths above). Both can also be configured via `.skidlcfg`.
