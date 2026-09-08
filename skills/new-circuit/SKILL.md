---
name: new-circuit
description: >-
  Starts or resumes a new PCB circuit design using the full interview → architecture
  → approval-gated pipeline. Use when the user asks to create a new circuit, start
  a design, add a new schematic, or resume an in-progress circuit. Reads
  pipeline_state.json to detect existing work before spawning the orchestrator.
---

# New Circuit

## When to use
- User asks to start, create, or design a new circuit
- User asks to resume a circuit that is in progress
- Invoked via `/skidl-ee:new-circuit`

## Procedure

1. Read `pipeline_state.json` (project root, see schema in `pipeline_state_schema.json`).
2. If `stage` is not `"initial"`, ask: "Resume current circuit **<circuit_name>** or start fresh?"
3. On **resume**, read `last_handoff` from the state file and read that one handoff file.
   That file — not this conversation — is the resume point. Report to the user:
   *"Resuming <circuit_name> at phase <N>. Last completed: <phase> (`<handoff path>`)."*
4. Spawn the `orchestrator` agent and pass **paths, not contents**:
   - the path to `pipeline_state.json`
   - the path in `last_handoff`
   - the user's stated intent (new vs resume)
5. The orchestrator runs the full pipeline:
   - Interview → Architecture → Part sourcing → SKiDL coding → ERC → Export

## Resuming after a context clear

The pipeline is designed so `/clear` is safe at any approval gate. Every phase writes a
handoff file before its context ends, so the design lives entirely in `handoffs/` +
`pipeline_state.json` — see `rules/phase-handoff.md`.

To resume: run `/new-circuit`, answer "resume". This skill reads `last_handoff` and hands
the orchestrator the pointer. Nothing from the cleared conversation is needed.

If `last_handoff` is null but `stage` is not `"initial"`, the last phase ended without
passing its handoff gate. Do not resume forward — tell the user which phase is incomplete
and offer to re-run it.

## Inputs
- `pipeline_state.json` — existing state (may be absent on first run)
- `handoffs/*.md` — per-phase handoff files (absent on first run)

## Output
- Updated `pipeline_state.json` with completed stages, handoff paths, and `last_handoff`
- `handoffs/NN_<phase>.md` — one per completed phase
- Files created by downstream agents: `SPEC.md`, `circuits/*.py`, `outputs/*.net`, `outputs/BOM.csv`

## Validation
- Do not hand off to orchestrator without reading pipeline state first
- Never skip the "resume or start fresh?" prompt when a non-initial stage exists
- Never resume from a phase whose handoff file is missing — re-run that phase instead
- Pass the orchestrator file paths, never file contents
