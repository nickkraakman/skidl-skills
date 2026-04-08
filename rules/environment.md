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

Monolithic (single-file):
```bash
KICAD9_SYMBOL_DIR="$KICAD_SYMBOL_DIR" .venv/bin/python circuits/<name>.py
```

Modular (package):
```bash
KICAD9_SYMBOL_DIR="$KICAD_SYMBOL_DIR" .venv/bin/python circuits/<name>/__main__.py
```

## KiCad Paths

Set `KICAD_SYMBOL_DIR` (or `KICAD9_SYMBOL_DIR`) before running circuits. Platform defaults:

| Platform | Typical path |
|---|---|
| macOS | `/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols` |
| Linux | `/usr/share/kicad/symbols` |
| Windows | `C:\Program Files\KiCad\9.0\share\kicad\symbols` |

The footprint equivalent is `KICAD9_FOOTPRINT_DIR` (replace `symbols` with `footprints` in the paths above). Both can also be configured via `.skidlcfg`.
