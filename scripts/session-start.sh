#!/bin/bash
set -uo pipefail

# Hook input (JSON on stdin) carries session_id; read it before anything else does.
INPUT="$(cat 2>/dev/null || true)"

# Per-session state shared with the other hooks. Keep this path rule identical to
# run-hook.sh and stop-check.py.
STATE_DIR="${TMPDIR:-/tmp}/skidl-skills"
mkdir -p "$STATE_DIR" 2>/dev/null

# Resolve the real Python interpreter ONCE. Version-manager shims (pyenv, asdf) cost
# ~0.5 s per call, and run-hook.sh starts Python on every tool call; with this cached
# it execs the interpreter directly instead.
if REAL_PY="$(python3 -c 'import sys; print(sys.executable)' 2>/dev/null)" && [ -x "$REAL_PY" ]; then
    printf '%s\n' "$REAL_PY" > "$STATE_DIR/python"
else
    REAL_PY="python3"
fi

# Session-start marker: stop-check.py compares circuit-file mtimes against it to tell
# "changed this session" from "changed in some earlier session". Only created on a
# fresh start — a resumed session keeps its original marker, so edits made before the
# resume still count as "this session".
SESSION_ID="$(printf '%s' "$INPUT" | "$REAL_PY" -c \
    'import sys, json; print(json.load(sys.stdin).get("session_id", ""))' 2>/dev/null)"
if [ -n "$SESSION_ID" ] && [ ! -f "$STATE_DIR/$SESSION_ID.start" ]; then
    touch "$STATE_DIR/$SESSION_ID.start"
fi

echo "=== SKiDL Plugin Session Start ==="

# Environment checks
if ! "$REAL_PY" -c "import skidl" 2>/dev/null; then
    echo "⚠️  SKiDL not found. Run: pip install skidl pyspice"
fi

if [ -z "${KICAD_SYMBOL_DIR:-}" ]; then
    echo "⚠️  KICAD_SYMBOL_DIR not set — part footprints may fail."
else
    echo "✓ KiCad symbols: $KICAD_SYMBOL_DIR"
fi

# Pipeline status
if [ -f "pipeline_state.json" ]; then
    echo "📋 Current pipeline:"
    "$REAL_PY" -c '
import json
with open("pipeline_state.json") as f:
    s = json.load(f)
erc = s.get("erc_status") or {}
print("  Circuit : {}".format(s.get("circuit_name", "unnamed")))
print("  Stage   : {}".format(s.get("stage", "unknown")))
print("  ERC     : {}".format("PASS" if erc.get("pass") else "FAIL / not run"))
print("  Last ERC: {}".format(erc.get("last_run", "never")))
print("  Handoff : {}".format(s.get("last_handoff") or "none — phase not gated"))
print("  Cache   : {}".format("off (blank slate)" if s.get("use_cache") is False else "on"))
' 2>/dev/null || echo "  (pipeline_state.json unreadable)"
else
    echo "⚠️  No pipeline_state.json yet — run /new-circuit"
fi

# Quick stats. Count both circuit layouts: monolithic circuits/<name>.py and modular
# circuits/<name>/*.py (the old `ls circuits/*.py` always read 0 in modular mode).
echo "📁 circuits/  : $(find circuits -name '*.py' -not -path '*/__pycache__/*' 2>/dev/null | wc -l | tr -d ' ') files"
echo "📁 datasheets/: $(ls datasheets/*.pdf 2>/dev/null | wc -l | tr -d ' ') PDFs"
echo "📁 outputs/   : $(ls outputs/ 2>/dev/null | wc -l | tr -d ' ') files"
echo "📁 handoffs/  : $(ls handoffs/*.md handoffs/05_blocks/*.md 2>/dev/null | wc -l | tr -d ' ') phase files"
echo "=== Ready for design work ==="
