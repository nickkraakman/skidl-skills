Run ERC on the current or specified circuit.

Usage: /run-erc [circuit_name]

1. If no circuit_name given, use the one in pipeline_state.json or ask the user.
2. Spawn the `erc-reviewer` agent (will be added in Phase 2; for now just run the script).
3. For Phase 1: simply run `python circuits/<circuit_name>.py`, capture ERC output, and display it.
4. If errors == 0 → mark circuit as PASS and update pipeline_state.json.
5. If errors > 0 → offer to re-invoke skidl-coder to fix them.