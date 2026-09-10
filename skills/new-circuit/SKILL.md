---
name: new-circuit
description: >-
  Starts or resumes a PCB circuit design and drives the whole pipeline: interview →
  architecture → sourcing → datasheets → SKiDL code → ERC → export, with an approval
  gate at every stage. Use when the user asks to create a new circuit, start a design,
  add a schematic, or resume an in-progress circuit.
---

# New Circuit — pipeline driver

You are the driver. You run in the main thread, you own `pipeline_state.json`, and you are
the only one who advances a stage. Phases 2–6 run as sub-agents; the interview and every
approval gate stay with you, because they need the user.

Stage order, agents, and models: `rules/design-workflow.md`. Handoff contract and gate:
`rules/phase-handoff.md`. Read both before the first spawn.

Plugin files (`rules/*`, `skills/*`, `scripts/*`) resolve under `${CLAUDE_PLUGIN_ROOT:-.}`.
Project files (`handoffs/*`, `circuits/*`, `architecture/*`) are relative to the project cwd.

## Start

1. Read `pipeline_state.json` (schema: `skills/new-circuit/pipeline_state_schema.json`).
   Missing or corrupt → recreate it from the schema.
2. `stage == "initial"` → phase 1. Otherwise ask: *"Resume **\<circuit_name\>** at phase
   \<N\>, or start fresh?"*
3. On resume, read the one file named by `last_handoff` — that file, not this conversation,
   is the resume point. Report: *"Resuming \<circuit_name\>. Last completed: \<phase\>
   (`<path>`)."*
4. `last_handoff` is null but `stage` is not `initial` → the last phase never passed its
   gate. Do not go forward: name the incomplete phase and offer to re-run it.

## Run a phase

**Phase 1** — conduct the interview yourself, following `skills/new-circuit/interview.md`.

**Phases 2–6** — spawn the agent for the stage with a pointer prompt, nothing more:

```
Read `handoffs/<NN>_<prev_phase>.md` first — it is your complete entry point.
Follow the phase protocol in `rules/phase-handoff.md`.
Circuit: <circuit_name>.  Your handoff output: `handoffs/<NN>_<your_phase>.md`.
<one or two lines of task-specific override, e.g. an escalation reason>
```

Never paste `SPEC.md`, BOM rows, net plans, datasheet summaries, or code into a spawn
prompt, and never pass a `model` override — the agent's frontmatter owns that. If a
sub-agent needs content, its entry-point handoff points at the file and it reads it in its
own context.

**Keep your own context thin.** Read handoffs and `pipeline_state.json`, not artifacts.
Reading one artifact to settle a routing question is allowed and is cheaper than a re-spawn;
carrying that artifact into the next spawn prompt is not. If you find yourself needing an
artifact repeatedly, the previous handoff was inadequate — say so and have it rewritten.

## After a phase

1. Run the gate in `rules/phase-handoff.md`.
   - Cosmetic defect (missing front-matter field, missing section header, wrong path
     spelling): fix the handoff file yourself and note it.
   - Substantive defect (missing artifact, empty `## Next phase must`, unexplained
     `partial`): re-invoke the same agent once — *"Your handoff failed the gate: \<specific
     failure\>. Fix only the handoff file — do not redo the phase work."* Fails twice → halt
     and report. Never write another agent's handoff content yourself.
2. Update `pipeline_state.json`: `stage`, the phase's `handoffs.<phase>` path,
   `last_handoff`, and any counter that moved.
3. Summarize to the user from the handoff's `## Receipt`, then ask:
   *"Approve to continue to \<next stage\>? (yes / modify / abort)"* — advance only on an
   explicit yes.
4. Offer the checkpoint, verbatim, when the phase produced large artifacts (architecture,
   sourcing, datasheets, coding) or the conversation has run long:

   > Context checkpoint — phase \<N\> is fully on disk (`handoffs/<NN>_<phase>.md`).
   > You may run `/clear` now and resume with `/new-circuit`; nothing will be lost.

   Never run `/clear` yourself, and never advance a stage in the same message.

## Stage 5 — coding mode

Count the `## Block manifest` rows in `handoffs/02_architecture.md`. Set `coding_mode`.

**Monolithic (≤3 blocks):** spawn one `skidl-coder`.

**Modular (>3 blocks):**

1. Create `circuits/<circuit_name>/`.
2. Build `block_manifest` in `pipeline_state.json` by joining three handoff tables — no
   artifact reads:

   | Field | Source |
   |---|---|
   | `block_id`, `block_name`, `function_signature`, `interface_nets` | `02_architecture.md` → `## Block manifest` |
   | `parts` (ref designators) | `03_sourcing.md` → `## Parts by block` |
   | `datasheet_summaries` | `04_datasheets.md` → `## Summaries by block` |

   A missing or incomplete table is a gate failure for that phase, not a reason to open the
   artifact.
3. **Group blocks into work orders.** Every coder pays a fixed read-in (rules, three
   handoffs, datasheet summaries) before writing a line, so a 3-part block like `aux_io`
   costs nearly as much as the FPGA block. Put each **complex** block — analog front end,
   ADC/FPGA/MCU, anything with a keystone IC — in its own work order. Pack **simple**
   blocks (connectors, protection, LEDs, straightforward regulators) **2–3 to a work
   order**. Target ≤ 4–5 work orders for a typical design.
4. **Spawn at most 3 coders at a time** (`run_in_background: true`); start the next as one
   reports. In the measured run, 9 parallel coders tripped the account's spend limit
   together and all died, delivering 4 of 9 files for a third of the run's subagent cost.
   Three concurrent coders is the throughput/risk balance. Each work order is a pointer —
   the signatures and ref designators are the only inline data, because they are the
   blocks' contract:

   ```
   Read `handoffs/04_datasheets.md` first, then only the artifacts it points at for your
   blocks. Follow `rules/phase-handoff.md`.
   Circuit: <circuit_name>.
   Block: <block_id> — <block_name>
     Function signature (verbatim): <function_signature>
     Interface nets: <interface_nets>
     Your parts (ref designators only): <parts>
     Output file: circuits/<circuit_name>/<block_id>.py
     Your handoff output: handoffs/05_blocks/<block_id>.md
   [Block: … repeated for each block in this work order]
   ```
5. When all blocks report, spawn `skidl-assembler` pointed at `handoffs/05_blocks/*.md` —
   those handoffs, not the architecture, carry each block's **final** signature.

## Recovery

Caps and routing are in `rules/design-workflow.md` § Recovery loops. Operationally:

- **Sourcing `failed`, or `partial` with entries in `sourcing/sourcing_failures.md`** →
  do not advance to datasheets. Re-invoke `circuit-architect` pointed at
  `handoffs/03_sourcing.md` with the instruction to substitute the failed parts and
  rewrite `handoffs/02_architecture.md` with `revision:` bumped. Then re-run sourcing.
  Count in `sourcing_escalation_count`. A `partial` whose gaps are all **downstream
  work** — footprints to confirm, custom footprints or symbols to build, values to
  compute from a datasheet — is not a sourcing failure: every part is sourced, and the
  architect has nothing to substitute. It passes the gate (gaps named under
  `## Carried forward`) and advances, with those gaps named in the datasheet work order.
- **Coding escalation** (`escalation_reason` in the coding handoff) → straight to
  `circuit-architect`; never retry the coder. Count in `architecture_rework_count`.
- **ERC still failing after the coder's 3 attempts** → read `## Carried forward` in
  `handoffs/05_coding.md` (not the raw error log), tell the user the count and error types,
  and offer: retry / escalate to architect / abort. Count in `erc_iteration_count`.
- **Modular ERC failure** → attribute each error to a block by mapping its ref designators
  through `block_manifest[].parts`: one block's fault → re-spawn that block coder only;
  inter-block wiring → re-spawn the assembler; pin or topology conflict → architect.

**When a sub-agent dies instead of finishing** — the task notification says `failed`, or
its result is a mid-sentence fragment rather than a receipt:

1. **Check the disk before anything else.** Read its handoff (written first, per
   `rules/phase-handoff.md`) and list its artifacts. A kill after real progress is a
   resume, not a restart.
2. **API rate or spend limit** (HTTP 429, "spend limit", "session limit resets <time>"):
   re-spawning immediately just dies again. Wait for the stated reset, then resume **one
   agent at a time** — never a parallel burst, which is what trips the limit.
3. **Context exhaustion.** The signature: resuming it returns the *same* result text at
   nearly the same token count (~200 k) with no new files on disk — each resume replays
   the whole transcript and dies at the same spot. **Never resume such an agent again.**
   Spawn a fresh one whose work order lists what is already on disk as *done — do not
   redo*, and narrows the scope to what remains.
4. Do not do the sub-agent's work in the driver thread unless no sub-agent can run at all,
   and then say so to the user. The driver's context is the most expensive in the
   pipeline — every turn re-reads everything the conversation has accumulated.

At any cap, halt and hand the user a consolidated diagnostic. Never export a netlist, BOM,
or XML until phase 6 reports 0 ERC errors **and** valid footprints.

## pipeline_state.json

You are the only writer — sub-agents return receipts, they do not touch this file. Its full
field list is `skills/new-circuit/pipeline_state_schema.json`; two things the schema cannot
say:

- A phase whose `handoffs.<phase>` entry is `null` has **not** passed its gate, whatever any
  `*_complete` flag says. `last_handoff` is the resume point and must always match the most
  recently gated phase. A skipped datasheet phase records the string `"skipped"`.
- Each `block_manifest` entry: `block_id`, `block_name`, `filename`, `interface_nets`,
  `parts`, `status` (`pending|in_progress|syntax_ok|erc_fail|done`), `erc_errors_attributed`.
