#!/bin/bash
set -euo pipefail

# Read JSON from stdin (Claude hook format)
INPUT=$(cat)
FILE_PATH=$(echo "$INPUT" | python3 -c "
import sys, json
print(json.load(sys.stdin).get('path', ''))
" 2>/dev/null || echo "")

# Only act on circuit Python files
if [[ "$FILE_PATH" =~ circuits/.*\.py$ ]]; then
    echo "=== Post-write hook: Checking $FILE_PATH ==="
    
    RESULT=$(python3 -m py_compile "$FILE_PATH" 2>&1)
    if [ $? -ne 0 ]; then
        echo "⚠️  SYNTAX ERROR in $FILE_PATH:"
        echo "$RESULT"
        echo "→ Fix required before continuing."
        exit 1
    fi
    
    echo "✓ $FILE_PATH syntax OK"

    # Validate footprints against KiCad library + project-local footprints/
    VALIDATE_SCRIPT="$(dirname "$0")/validate-footprints.py"
    if [ -f "$VALIDATE_SCRIPT" ]; then
        FP_RESULT=$(python3 "$VALIDATE_SCRIPT" "$FILE_PATH" 2>&1)
        FP_EXIT=$?
        echo "$FP_RESULT"
        if [ $FP_EXIT -ne 0 ]; then
            echo "→ Fix footprints before continuing. Use generate-footprint.py for custom packages."
            exit 1
        fi
    fi
fi

exit 0