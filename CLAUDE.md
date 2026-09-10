# SKiDL PCB Design Plugin

AI-assisted KiCad PCB design using the SKiDL Python library.

## Quick Start

- **New design / resume:** `/new-circuit` — drives the whole pipeline from this thread
- **Design review:** `/design-review`
- **Find a part:** `/find-part`
- **Run a circuit:** monolithic `.venv/bin/python circuits/<name>.py`, modular
  `.venv/bin/python -m circuits.<name>` — with `KICAD9_SYMBOL_DIR` including `$PWD/symbols`
  (see `rules/environment.md`)

## File paths

Plugin files — `rules/*`, `skills/*`, `scripts/*`, `agents/*` — live under
`${CLAUDE_PLUGIN_ROOT}`, which is this repo's root when working in the plugin repo itself.
Resolve them as `${CLAUDE_PLUGIN_ROOT:-.}/<path>`. Project files — `handoffs/*`, `circuits/*`,
`architecture/*`, `sourcing/*`, `datasheets/*`, `outputs/*`, `SPEC.md`,
`pipeline_state.json` — are relative to the project working directory.

## Rules

Each rule file owns one subject. Do not restate its content elsewhere — link to it.

| Rule | Scope | Owns |
|---|---|---|
| `environment.md` | always | Python, KiCad paths (cross-platform), run commands |
| `project-layout.md` | always | Directory structure |
| `design-workflow.md` | always | Pipeline stage table, coding modes, agents + models, recovery loops, hooks |
| `phase-handoff.md` | always | Phase protocol, handoff format, the advance gate |
| `skidl-syntax.md` | `**/*.py` | Code standards, syntax reference, ERC and footprint rules |
| `kicad-footprints.md` | `**/*.kicad_mod` | Footprint file format, custom libraries |

Part-lookup tools and sourcing rules live in the `find-part` skill; ERC message
classification lives in the `erc-rules` skill.

## Scripts

Deterministic tools that replace turns of by-hand lookup. Each script's docstring is its
manual (`--help`).

| Script | Does | Used by |
|---|---|---|
| `stock-check.py` | Batch JLCPCB stock/tier/price for many parts or a whole BOM | part-sourcer (no MCP) |
| `find-symbol.py` | Which parts have a KiCad symbol, before coding | part-sourcer, librarian |
| `fetch-datasheet.py` | Parallel PDF download; rejects HTML and wrong-part PDFs | datasheet-librarian |
| `pdf-table.py` | Pin/ball table from a PDF → CSV, with per-bank counts | datasheet-librarian |
| `part-cache.py` | Cross-project cache of summaries/PDFs/symbols by MPN; off for blank-slate runs | datasheet-librarian |
| `validate-footprints.py` | Every footprint string resolves to a `.kicad_mod` | sourcer, coders, reviewer |
| `generate-footprint.py` | Custom footprint from pad data | librarian, coders |
| `partdoc.py` | Shared "is this PDF the right part?" check (module) | fetch-datasheet, part-cache |
| `guard-bash.py`, `stop-check.py`, `post-write.sh`, `session-start.sh`, `run-hook.sh` | Hooks | `hooks/hooks.json` |
