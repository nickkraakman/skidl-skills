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
fi

exit 0