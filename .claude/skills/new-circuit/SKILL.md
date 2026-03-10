Start a brand-new circuit design (or resume an existing one).

1. Read pipeline_state.json.
2. If a design is in progress, ask: "Resume current circuit or start fresh?"
3. Spawn a `circuit-orchestrator` agent and hand over control.
4. The orchestrator will run the full interview → architecture → approval-gated pipeline.