---
description: Design pipeline stages, agents, skills, MCP tools, and hooks
alwaysApply: true
---

# Design Workflow

The full pipeline is orchestrated end-to-end. Each stage requires explicit user approval before advancing.

**Phases are context-isolated.** Nothing carries between them except a handoff file on
disk: each phase reads its predecessor's handoff before starting, writes its own before
returning, and then its context is gone. The contract is in `rules/phase-handoff.md`.

| # | Stage | Reads | Writes handoff | Artifacts |
|---|-------|-------|----------------|-----------|
| 1 | `/new-circuit` → `requirements-interviewer` | the user | `handoffs/01_requirements.md` | `SPEC.md` |
| 2 | `circuit-architect` | `01_requirements.md` | `handoffs/02_architecture.md` | `architecture/*` |
| 3 | `part-sourcer` | `02_architecture.md` | `handoffs/03_sourcing.md` | `sourcing/sourced_bom.md` |
| 4 | `datasheet-librarian` | `03_sourcing.md` | `handoffs/04_datasheets.md` | `datasheets/*.pdf` + summaries |
| 5 | coding stage (mode by block count) | `04_datasheets.md` | `handoffs/05_coding.md` | `circuits/*` |
| 6 | `erc-reviewer` | `05_coding.md` | `handoffs/06_erc.md` | `erc_report.md` — **0 errors** required |
| 7 | `/design-review` | `06_erc.md` | — | `outputs/design_review.md` |
| 8 | Export | `06_erc.md` | — | `generate_netlist()` + `generate_xml()` |

Stage 5 mode:
- **Monolithic** (<=3 blocks): `skidl-coder` → `circuits/<name>.py`
- **Modular** (>3 blocks): `skidl-block-coder` (parallel, one per block, each writing
  `handoffs/05_blocks/<block_id>.md`) → `skidl-assembler` → `circuits/<name>/__main__.py`

**Recovery loops are automatic:** sourcing failures re-invoke the architect; ERC failures loop back to the coder (up to 3×); unresolvable failures escalate to the user. A re-invoked phase overwrites its handoff file and bumps `revision:`, so downstream phases never read a stale one.

**Context checkpoints:** because every phase's output is on disk, running `/clear` at any
approval gate is safe. Resume with `/new-circuit` → "resume"; it reads `last_handoff` from
`pipeline_state.json` and picks up exactly where the pipeline stopped.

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
