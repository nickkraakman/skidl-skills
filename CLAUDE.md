# SKiDL PCB Design Project

## Environment
- Python: 3.10+ in `.venv/` (`/usr/local/bin/python3.10`)
- SKiDL: 2.x (`pip install skidl`)
- Run circuits (monolithic): `KICAD8_SYMBOL_DIR="/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols" .venv/bin/python circuits/<name>.py`
- Run circuits (modular): `KICAD8_SYMBOL_DIR="/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols" .venv/bin/python circuits/<name>/__main__.py`
- KiCad symbols: `/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols` (also set via `.skidlcfg`)
- Output directory: `outputs/` (netlists, BOMs, XMLs)
- Datasheets: `datasheets/<MPN>.pdf`

## Project Layout
- `circuits/` — SKiDL circuit files. Two modes:
  - **Monolithic** (<=3 blocks): `circuits/<name>.py` — single file per circuit
  - **Modular** (>3 blocks): `circuits/<name>/` — Python package with one file per block:
    - `__init__.py` — empty package marker
    - `__main__.py` — assembly: imports blocks, wires nets, ERC, netlist
    - `<block_id>.py` — one `@SubCircuit` function per functional block
- `outputs/` — generated netlists (`.net`), BOMs (`.xml`), schematics (`.svg`)
- `datasheets/` — PDFs named by MPN + `<MPN>_SUMMARY.md` per part
- `architecture/` — block diagram, net plan, IC selection, skeleton BOM, design risks
- `sourcing/` — `sourced_bom.md`, `sourcing_failures.md`
- `requirements.md` — captured design requirements
- `pipeline_state.json` — current pipeline stage and status (schema in `.claude/skills/new-circuit/pipeline_state_schema.json`)

## Design Workflow

The full pipeline is orchestrated end-to-end. Each stage requires explicit user approval before advancing.

1. `/new-circuit` — interview agent captures requirements → `requirements.md`
2. `circuit-architect` agent → `architecture/` files (block diagram, net plan, IC selection, skeleton BOM)
3. `part-sourcer` agent → `sourcing/sourced_bom.md` (JLCPCB stock + KiCad footprints)
4. `datasheet-librarian` agent → `datasheets/*.pdf` + summaries
5. Coding stage (orchestrator chooses mode based on block count):
   - **Monolithic** (<=3 blocks): `skidl-coder` → `circuits/<name>.py`
   - **Modular** (>3 blocks): `skidl-block-coder` (parallel, one per block) → `skidl-assembler` → `circuits/<name>/__main__.py`
6. `erc-reviewer` agent → `erc_report.md` — must show **0 errors** before proceeding
7. `/design-review` — full three-angle review (ERC + architecture sanity + code quality)
8. Export: `generate_netlist()` + `generate_xml()` inside `circuits/<name>.py`

**Recovery loops are automatic:** sourcing failures re-invoke the architect; ERC failures loop back to the coder (up to 3×); unresolvable failures escalate to the user.

## SKiDL Conventions
- Always `from skidl import *` at the top
- Use `dest=TEMPLATE` (not `TEMPLATE`) for parts instantiated multiple times
- Net naming: UPPERCASE for power rails (`VCC`, `GND`, `V3V3`), camelCase for signals (`txData`, `csBar`)
- Supply nets require `.drive = POWER` to pass ERC
- Always assign `ref`, `value`, and `footprint` on every Part before generating a netlist
- Footprints: KiCad format — `'Library.pretty:Footprint_Name'`
- `+=` is the only connection operator — never use `=` for net connections
- SKiDL slices `[2:4]` are **inclusive on both ends** (unlike Python)
- Group functional blocks into `@SubCircuit` decorated functions with docstrings
- Use `TEMPLATE` copies for repeated passives; never duplicate Part definitions
- See full syntax reference: `.claude/rules/skidl-syntax.md`
- **Modular block file template** (for circuits with >3 blocks):
  ```python
  """<Block Name> — <one-line description>
  Block from: architecture/block_diagram.md
  Interface nets: VIN, VOUT, GND
  """
  from skidl import *

  @SubCircuit
  def block_name(vin, vout, gnd):  # signature from block manifest
      """Docstring with Args."""
      # Parts, connections...
  ```
  - No `__main__` block, no `ERC()`, no `generate_netlist()` in block files
  - No cross-block imports — only `from skidl import *`
  - Assembly and ERC happen in `__main__.py` only

## ERC Rules (Non-negotiable)
- No floating pins on active ICs — use `NC` (the net object) for intentional no-connects: `U1['NC1'] += NC`
- No power pin conflicts (two `OUT` pins on the same net without isolation)
- Decoupling caps required on every IC VCC pin — 100 nF minimum, named `C_DECOUP_<IC_REF>`
- Pull-up/pull-down resistors required on all open-drain/open-collector pins
- `ERC()` must be called in `__main__` before `generate_netlist()`
- `generate_bom()` does not exist — use `generate_xml(file_='outputs/<name>_bom.xml')` instead
- "Insufficient drive current" warnings on power nets without `PWR_FLAG` are expected — not errors

## Available Agents
| Agent | Role |
|---|---|
| `orchestrator` | Runs the full pipeline, owns `pipeline_state.json`, enforces approval gates |
| `requirements-interviewer` | One-question-at-a-time design interview → `requirements.md` |
| `circuit-architect` | Produces `architecture/` files; can be re-invoked for sourcing/coding escalations |
| `part-sourcer` | Sources all BOM parts from JLCPCB; writes `sourcing/sourced_bom.md` |
| `datasheet-librarian` | Downloads and summarises datasheets for significant parts |
| `skidl-coder` | Writes ERC-passing SKiDL code (monolithic mode, <=3 blocks); retries up to 3× internally |
| `skidl-block-coder` | Writes a single `@SubCircuit` block file (modular mode, >3 blocks); syntax-check only |
| `skidl-assembler` | Assembles block files into `__main__.py`, runs full circuit ERC (modular mode only) |
| `erc-reviewer` | Runs ERC, classifies every message, produces `erc_report.md` |

## Available Skills (slash commands)
| Command | Purpose |
|---|---|
| `/new-circuit` | Start or resume a full circuit design pipeline |
| `/design-review` | Three-angle review: ERC + architecture + code quality |
| `/find-part` | Search JLCPCB / Mouser / DigiKey for a component |

## pcbparts MCP
The `pcbparts` MCP server provides live JLCPCB stock, pricing, and KiCad symbols.

| Task | Tool |
|---|---|
| Description search | `mcp__pcbparts__jlc_search` |
| Exact LCSC# / MPN | `mcp__pcbparts__jlc_get_part` |
| Stock check | `mcp__pcbparts__jlc_stock_check` |
| DigiKey cross-ref | `mcp__pcbparts__digikey_get_part` |
| Mouser cross-ref | `mcp__pcbparts__mouser_get_part` |
| KiCad footprint | `mcp__pcbparts__cse_get_kicad` |

**Sourcing rules:** JLCPCB Basic > Preferred > Extended. Stock must be > 100 units. Fallback: `skidl-part-search "<query>"` CLI.

## Hooks (automatic)
- **PreToolUse (Bash):** Blocks commands that would delete or overwrite `datasheets/`, `outputs/`, `circuits/`, or `sourcing/`
- **PostToolUse (Write):** Syntax-checks any `.py` file written to `circuits/`
- **SessionStart:** Validates environment (SKiDL, KiCad symbols) and prints current pipeline status
- **Stop:** Warns if any `circuits/*.py` was modified this session but ERC has not passed

## Commit Rules
- Never commit a `.net` file with ERC errors
- Always include a BOM XML alongside any netlist
- Datasheet PDFs must be saved to `datasheets/` before a part is used in a circuit
