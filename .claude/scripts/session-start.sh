#!/bin/bash
set -euo pipefail

echo "=== SKiDL Plugin Session Start ==="

# Environment checks
if ! python3 -c "import skidl" 2>/dev/null; then
    echo "⚠️  SKiDL not found. Run: pip install skidl pyspice"
fi

if [ -z "$KICAD_SYMBOL_DIR" ]; then
    echo "⚠️  KICAD_SYMBOL_DIR not set — part footprints may fail."
else
    echo "✓ KiCad symbols: $KICAD_SYMBOL_DIR"
fi

# Pipeline status
if [ -f "pipeline_state.json" ]; then
    echo "📋 Current pipeline:"
    python3 -c '
import json, datetime
with open("pipeline_state.json") as f:
    s = json.load(f)
print(f"  Circuit : {s.get("circuit_name", "unnamed")}")
print(f"  Stage   : {s.get("stage", "unknown")}")
print(f"  ERC     : {"PASS" if s.get("erc_status", {}).get("pass") else "FAIL / not run"}")
print(f"  Last ERC: {s.get("erc_status", {}).get("last_run", "never")}")
' 2>/dev/null || echo "  (pipeline_state.json readable)"
else
    echo "⚠️  No pipeline_state.json yet — run /new-circuit"
fi

# Quick stats
echo "📁 circuits/  : $(ls circuits/*.py 2>/dev/null | wc -l | tr -d ' ') files"
echo "📁 datasheets/: $(ls datasheets/*.pdf 2>/dev/null | wc -l | tr -d ' ') PDFs"
echo "📁 outputs/   : $(ls outputs/ 2>/dev/null | wc -l | tr -d ' ') files"
echo "=== Ready for design work ==="