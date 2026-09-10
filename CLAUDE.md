# SKiDL PCB Design Plugin

AI-assisted KiCad PCB design using the SKiDL Python library.

## Quick Start

- **New design / resume:** `/new-circuit` — drives the whole pipeline from this thread
- **Design review:** `/design-review`
- **Find a part:** `/find-part`
- **Run a circuit:** `.venv/bin/python circuits/<name>.py` (set `KICAD_SYMBOL_DIR` first — see `rules/environment.md`)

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
