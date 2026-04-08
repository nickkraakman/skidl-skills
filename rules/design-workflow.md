---
description: Design pipeline stages, agents, skills, MCP tools, and hooks
alwaysApply: true
---

# Design Workflow

The full pipeline is orchestrated end-to-end. Each stage requires explicit user approval before advancing.

1. `/new-circuit` — interview agent captures requirements → `SPEC.md`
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

## Available Agents

| Agent | Role |
|---|---|
| `orchestrator` | Runs the full pipeline, owns `pipeline_state.json`, enforces approval gates |
| `requirements-interviewer` | One-question-at-a-time design interview → `SPEC.md` |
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
- **PostToolUse (Write):** Syntax-checks any `.py` file written to `circuits/`, then validates all footprint strings against KiCad library + `footprints/`
- **SessionStart:** Validates environment (SKiDL, KiCad symbols) and prints current pipeline status
- **Stop:** Warns if any `circuits/*.py` was modified this session but ERC has not passed
