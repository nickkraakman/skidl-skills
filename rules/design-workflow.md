---
description: Design pipeline stages, agents, coding modes, recovery loops, hooks
alwaysApply: true
---

# Design Workflow

`/new-circuit` drives the pipeline **from the main thread**. Phases 2–6 run as sub-agents.
Phase 1 and every approval gate stay in the main thread, because they need user turns —
a sub-agent cannot hold a conversation with the user.

**Phases are context-isolated.** The only thing that crosses a phase boundary is a handoff
file on disk. The contract is `rules/phase-handoff.md`.

## Pipeline

Single source of truth for stage order, handoff files, and artifacts. Do not restate it
elsewhere — link here.

| # | Phase | Runs as | Reads | Writes handoff | Artifacts |
|---|-------|---------|-------|----------------|-----------|
| 1 | requirements | main thread (`skills/new-circuit/interview.md`) | the user | `handoffs/01_requirements.md` | `SPEC.md` |
| 2 | architecture | `circuit-architect` | `01_requirements.md` | `handoffs/02_architecture.md` | `architecture/*` |
| 3 | sourcing | `part-sourcer` | `02_architecture.md` | `handoffs/03_sourcing.md` | `sourcing/sourced_bom.md` **+ `sourced_bom.csv`** |
| 4 | datasheets | `datasheet-librarian` | `03_sourcing.md` | `handoffs/04_datasheets.md` | `datasheets/*` |
| 5 | coding | `skidl-coder` **or** `skidl-block-coder`×N + `skidl-assembler` | `04_datasheets.md` | `handoffs/05_coding.md` (+ `05_blocks/<id>.md`) | `circuits/*` |
| 6 | erc | `erc-reviewer` | `05_coding.md` | `handoffs/06_erc.md` | `erc_report.md` — **0 errors** required |
| 7 | review (optional) | main thread (`/design-review`) | `06_erc.md` | — | `outputs/design_review.md` |
| 8 | export | main thread | `06_erc.md` | — | `outputs/*.net`, `outputs/*_bom.xml` |

Phase 4 is skippable: if the sourcing handoff's `## Next phase must` names no part needing
a datasheet (all-passive designs), the driver records `datasheets: "skipped"` in
`pipeline_state.json` and phase 5 reads `handoffs/03_sourcing.md` as its entry point.

## Stage 5 mode

Decided from the `## Block manifest` row count in `handoffs/02_architecture.md`:

- **≤3 blocks → monolithic**: one `skidl-coder` → `circuits/<name>.py`
- **>3 blocks → modular**: `skidl-block-coder` work orders — complex blocks alone,
  simple blocks 2–3 per order — dispatched **one at a time**, then `skidl-assembler` →
  `circuits/<name>/__main__.py`. Grouping and the dispatch rule are in
  `skills/new-circuit/SKILL.md` § Stage 5.

## Agents

| Agent | Model | Role |
|---|---|---|
| `circuit-architect` | opus | Topology and IC selection → `architecture/*`; re-invoked on sourcing/coding escalation |
| `part-sourcer` | sonnet | Real in-stock MPNs + footprints → `sourcing/sourced_bom.md` |
| `datasheet-librarian` | sonnet | Datasheet PDFs + `<MPN>_SUMMARY.md` per significant part |
| `skidl-coder` | opus | Monolithic circuit code; runs and fixes ERC (≤3 attempts) |
| `skidl-block-coder` | opus | One `@SubCircuit` block file; syntax-check only |
| `skidl-assembler` | opus | Wires blocks into `__main__.py`; runs full-circuit ERC |
| `erc-reviewer` | opus | Independent ERC + footprint gate → `erc_report.md` |

Model choice follows one rule: **engineering judgment runs on opus, lookup and transcription
run on sonnet.** Each agent's frontmatter is authoritative — never pass a `model` override
when spawning, or the two drift apart.

## Skills

| Command | Purpose |
|---|---|
| `/new-circuit` | Start or resume the pipeline (this is the driver) |
| `/design-review` | Three-angle review: ERC + architecture + code quality |
| `/find-part` | Part search and sourcing rules — owns the pcbparts MCP tool list |
| `erc-rules` | ERC message classification and fix patterns (auto-loaded when reading ERC output) |

## Recovery loops

Automatic, driven from the main thread:

- **Sourcing failure** (`status: partial`/`failed` on 03) → re-invoke `circuit-architect`,
  then re-run sourcing. Cap: 2 rounds → ask the user.
- **ERC failure** → back to the coder(s). Cap: 3 attempts per block, 9 total → ask the user.
- **Coding escalation** (`pin_count_mismatch`, `unsupported_mode`, `fundamental_conflict`) →
  straight to `circuit-architect`, never a coder retry. Cap: 2 reworks → ask the user.
- **A sub-agent killed mid-run** (rate/spend limit, or context exhaustion) is not a phase
  failure and doesn't count against these caps. Check its on-disk handoff, then resume or
  re-spawn narrowed, per `skills/new-circuit/SKILL.md` § Recovery — which waits out a stated
  limit reset on its own rather than handing the stall to the user.

A re-invoked phase overwrites its handoff and bumps `revision:`, so no phase ever reads a
stale one.

## Hooks (automatic)

All four are plain scripts — no model calls. The Bash guard fires on every Bash call (710
in one measured run), so it has to be instant. Python hooks go through
`scripts/run-hook.sh`, which execs the interpreter that `session-start.sh` resolved once.
A pyenv/asdf shim measured 18× slower per call.

- **PreToolUse (Bash)** — `guard-bash.py` blocks commands that would delete or overwrite an
  **existing** file under `datasheets/`, `outputs/`, `circuits/`, or `sourcing/`. Creating
  new files there is allowed. It parses the command text, so a write done inside a script
  is out of its sight; edit circuit files with Write/Edit.
- **PostToolUse (Write|Edit)** — syntax-checks every `circuits/**.py` and validates its
  footprint strings; agents do not need to run the validator by hand after a Write or Edit.
  Note what this does *not* cover: footprint validation checks that a library file exists,
  never which package variant the sourced MPN ships in. That check is `validate-bom.py`,
  which has to build the circuit and so is a gate step (`rules/phase-handoff.md` § Gate
  item 5), not a per-write hook.
- **SessionStart** — caches the interpreter path, writes the session-start marker, then
  environment check + current pipeline status
- **Stop** — `stop-check.py` warns (non-blocking `systemMessage`) when circuit code changed
  this session and ERC hasn't verified it since. It warns rather than blocks: a blocking
  Stop hook with a persistent condition forces Claude to continue indefinitely, and faking
  an ERC pass is the easy way out of that loop.
