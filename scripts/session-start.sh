#!/bin/bash
set -uo pipefail

echo "=== SKiDL Plugin Session Start ==="

# Environment checks
if ! python3 -c "import skidl" 2>/dev/null; then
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
    python3 -c '
import json
with open("pipeline_state.json") as f:
    s = json.load(f)
erc = s.get("erc_status") or {}
print("  Circuit : {}".format(s.get("circuit_name", "unnamed")))
print("  Stage   : {}".format(s.get("stage", "unknown")))
print("  ERC     : {}".format("PASS" if erc.get("pass") else "FAIL / not run"))
print("  Last ERC: {}".format(erc.get("last_run", "never")))
print("  Handoff : {}".format(s.get("last_handoff") or "none — phase not gated"))
' 2>/dev/null || echo "  (pipeline_state.json unreadable)"
else
    echo "⚠️  No pipeline_state.json yet — run /new-circuit"
fi

# Quick stats
echo "📁 circuits/  : $(ls circuits/*.py 2>/dev/null | wc -l | tr -d ' ') files"
echo "📁 datasheets/: $(ls datasheets/*.pdf 2>/dev/null | wc -l | tr -d ' ') PDFs"
echo "📁 outputs/   : $(ls outputs/ 2>/dev/null | wc -l | tr -d ' ') files"
echo "📁 handoffs/  : $(ls handoffs/*.md handoffs/05_blocks/*.md 2>/dev/null | wc -l | tr -d ' ') phase files"
echo "=== Ready for design work ==="
