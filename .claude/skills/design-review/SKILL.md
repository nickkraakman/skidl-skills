---
name: design-review
description: >
  Comprehensive multi-angle design review skill. Run via /skidl-ee:design-review.
  Performs parallel checks: ERC (via erc-reviewer agent), architecture sanity,
  and SKiDL code quality. Aggregates into outputs/design_review.md.
  Auto-loaded or invoked directly when user wants a full review.
---

# Design Review Procedure (invoke with /skidl-ee:design-review)

**When to use:**
- Before exporting netlist
- After skidl-coder finishes
- User requests "review the circuit" or "design review"

**Run three parallel reviews:**

1. **Electrical Rules (ERC)**
   - Spawn `erc-reviewer` agent (it already uses erc-rules skill)
   - Get erc_report.md

2. **Architecture Sanity**
   - Re-read requirements.md + architecture/ folder
   - Check:
     - All functional blocks present?
     - Power budget realistic?
     - Net plan complete and matches code?
     - Design risks mitigated?
   - Flag missing decoupling, protection, EMI issues

3. **Code Quality & SKiDL Style**
   - Read current circuit .py file(s)
   - Verify using skidl-syntax + circuit-patterns skills:
     - Every part has ref/value/footprint?
     - @subcircuit used correctly?
     - Decoupling caps named C_DECOUP_* ?
     - NC() on unused pins?
     - Net naming (UPPERCASE power, camelCase signals)?
     - ERC() call present?
     - Comments explain architecture mapping?

**Output:**
- Write `outputs/design_review.md`
- Structure:
```bash
Design Review — <circuit_name>

Summary
ERC: PASS/FAIL | Architecture: OK/Issues | Code: OK/Issues
Severity: HIGH/MEDIUM/LOW issues found

Detailed Findings
(sorted by severity, with exact fix suggestions)
```

- Include a table of issues with priority and suggested SKiDL fix snippets

**After review:**
- Update `pipeline_state.json` with review status
- If HIGH severity issues → offer to auto-fix (spawn `skidl-coder` agent with report)
- If clean → declare ready for BOM/netlist export

Invoke it directly with `/skidl-ee:design-review [circuit_name]` or let the orchestrator call it.