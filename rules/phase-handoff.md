---
description: Phase handoff contract — every pipeline phase ends by writing a handoff file and clearing context
alwaysApply: true
---

# Phase Handoff Contract

The pipeline is **context-isolated**. No phase inherits the conversation of the phase
before it. The *only* thing that crosses a phase boundary is a file on disk.

```
Phase N ──writes──> handoffs/NN_<phase>.md ──read by──> Phase N+1
   │                                                        │
   └── context discarded ────────────────────────────────── ┘
```

Every phase obeys three rules, in this order:

1. **Read in** — before doing any work, read the preceding phase's handoff file. It is
   your entry point. Read the artifacts it points you at, and nothing else.
2. **Write out** — before returning, write your own handoff file. Everything the next
   phase needs must be in it. Assume nobody remembers what you were told.
3. **Clear** — return a receipt of **10 lines or fewer** to the orchestrator, then let
   your context go. Do not paste artifacts, code, tables, or BOM rows into your return.

## Handoff filenames

| # | Phase | Written by | Handoff file | Consumed by |
|---|-------|-----------|--------------|-------------|
| 1 | requirements | `requirements-interviewer` | `handoffs/01_requirements.md` | `circuit-architect` |
| 2 | architecture | `circuit-architect` | `handoffs/02_architecture.md` | `part-sourcer` |
| 3 | sourcing | `part-sourcer` | `handoffs/03_sourcing.md` | `datasheet-librarian` |
| 4 | datasheets | `datasheet-librarian` | `handoffs/04_datasheets.md` | coder(s) |
| 5 | coding | `skidl-coder` or `skidl-assembler` | `handoffs/05_coding.md` | `erc-reviewer` |
| 5b | block coding | `skidl-block-coder` | `handoffs/05_blocks/<block_id>.md` | `skidl-assembler` |
| 6 | erc | `erc-reviewer` | `handoffs/06_erc.md` | export / `/design-review` |

Rework re-invocations **overwrite** their phase's handoff file and bump `revision` in the
front matter. History is preserved by git, not by accumulating files.

## Handoff file format

Every handoff file uses this exact skeleton. Sections are mandatory; write `_None._`
rather than deleting one.

```markdown
---
phase: 02_architecture
agent: circuit-architect
circuit: <circuit_name>
written: <YYYY-MM-DDTHH:MM:SSZ>
status: complete | partial | failed
revision: 1
next_phase: 03_sourcing
---

# Phase 2 handoff — Architecture

## Decisions
Decisions the next phase must honour and cannot re-derive from the artifacts.
One line each, imperative and specific. Include the *why* when a reader could
reasonably choose otherwise.

## Artifacts
| File | Contains | Read it when |
|------|----------|--------------|
| `architecture/net_plan.md` | Every net, type, connected refs | Always — before writing any code |

## Next phase must
Numbered, executable instructions addressed to the next agent by name.

## Carried forward
Unresolved constraints, deferred choices, user preferences from the interview
that still bind. Each with the reason it is still open.

## Do not redo
Work already settled. The next phase must not re-litigate these.

## Receipt
3–6 lines. Counts and status only. This is what the orchestrator sees.
```

## Writing a good handoff

- **Self-contained.** The next agent starts cold. If a fact only exists in your
  conversation, it is lost unless you write it down.
- **Point, don't paste.** Reference `sourcing/sourced_bom.md`; never inline it. Handoffs
  stay under ~150 lines.
- **Carry the *why*.** "Chose TPS62840 over MP2315 — 60nA Iq, spec requires 10µA sleep
  budget" survives; "chose TPS62840" invites the next phase to second-guess it.
- **Name names.** Exact ref designators, exact net names, exact file paths, exact MPNs.
- **State what is broken.** A `status: partial` handoff that honestly lists two unsourced
  parts is worth more than a `complete` one that hides them.

## Context clearing

An agent cannot erase its own context window. "Clear" is achieved structurally:

- **Sub-agents** run in their own context, which is destroyed on return. Writing the
  handoff *before* returning is what makes that destruction safe.
- **The orchestrator** stays thin on purpose: it reads handoff files, never artifacts,
  and passes sub-agents *paths*, never file contents.
- **The user** gets a context checkpoint at every approval gate. Because all state lives
  in `handoffs/` + `pipeline_state.json`, the user may run `/clear` at any gate and
  resume with `/new-circuit` with zero loss.

## Validation

A phase is not complete until:
- [ ] its handoff file exists and parses (front matter + all six sections)
- [ ] every file listed under `## Artifacts` actually exists on disk
- [ ] `pipeline_state.json` records the handoff path under `handoffs`
- [ ] the return receipt is ≤10 lines and pastes no artifact content
