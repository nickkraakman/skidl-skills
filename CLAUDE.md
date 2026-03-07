# SKiDL PCB Design Project

## Environment
- Python: 3.10+
- SKiDL: 2.x (`pip install skidl`)
- KiCad symbol libraries: $KICAD_SYMBOL_DIR (set in .env)
- Output directory: ./outputs/ (netlists, BOMs, SVGs)
- Datasheets: ./datasheets/<MPN>.pdf

## SKiDL Conventions
- Always `from skidl import *` at the top
- Use `TEMPLATE` for parts instantiated multiple times
- Net naming: UPPERCASE for power rails (VCC, GND, V3V3), camelCase for signals (txData, csBar)
- Use `Net('GND')` as the global ground reference — never leave pins floating without intent
- Always assign `ref`, `value`, and `footprint` before generating netlists
- Footprints use KiCad format: `'Library.pretty:Footprint_Name'`
- Run `ERC()` before exporting any netlist
- Group related components into @subcircuit functions for reuse

## Project Layout
- `circuits/` — SKiDL .py source files (one circuit per file)
- `outputs/` — generated netlists (.net), BOMs (.csv), schematics (.svg)
- `datasheets/` — PDFs, named by MPN (e.g., `AMS1117-3.3.pdf`)
- `tests/` — ERC test scripts
- `requirements.md` — captured design requirements from interview

## Design Workflow
1. Run `/new-circuit` to capture requirements via interview agent
2. Architect agent produces block diagram + net list
3. Part sourcer finds real parts with stock & pricing
4. SKiDL coder writes the circuit
5. Run `/run-erc` — must pass with 0 errors before committing
6. Run `/export-netlist` to produce KiCad-ready output
7. Run `/generate-bom` for procurement

## ERC Rules (Non-negotiable)
- No unconnected pins on active ICs (use NC() for intentional no-connects)
- No power pin conflicts (no two outputs tied together without a resistor)
- Decoupling caps required on every IC VCC pin (100nF minimum)
- Pull-up/pull-down resistors on all open-drain/open-collector pins

## pcbparts MCP
The `pcbparts` MCP server is available for live part lookup.
Use it via the part-sourcer agent or `/find-part` command.
Always verify: JLCPCB stock > 100 units for basic/preferred parts.
Can also use the `skidl-part-search` command to search for parts, see: https://devbisme.github.io/skidl/#command-line-searching

## Commit Rules
- Never commit a .net file with ERC errors
- Always include a BOM.csv alongside any netlist
- Datasheet PDFs must be saved before a part is used in a circuit