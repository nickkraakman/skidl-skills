#!/usr/bin/env python3
"""Stop hook — warn when circuit code changed this session without a passing ERC.

Replaces an `agent` hook that started a full agent at every main-thread stop just to
read one JSON file and compare some timestamps. Same check, as a script.

Warns when BOTH hold:
  * a `circuits/**/*.py` file was modified this session (after the marker that
    `session-start.sh` writes), and
  * ERC has not verified it — `erc_status.pass` is false, or the newest circuit file is
    newer than `erc_status.last_run`.

A session that never touched circuit code is left alone whatever `erc_status` says: no
circuit exists before stage 5, so a design paused earlier has nothing to run ERC on.

This WARNS, it does not block. A blocking Stop hook (exit 2) forces Claude to keep
going, and the current hook input documents no `stop_hook_active` flag to break the
loop — with a condition that persists (ERC genuinely failing) Claude would be forced to
continue indefinitely, and the path of least resistance out of that loop is faking an
ERC pass, which is exactly what this hook exists to prevent. The warning is shown to
the user via `systemMessage`; the export gate itself is enforced by the pipeline.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime
from pathlib import Path

WARNING = ("Circuit modified but ERC not verified or failed. Run /design-review before "
           "exporting netlists or ordering PCBs.")


def marker_path(session_id: str) -> Path:
    # Same rule as session-start.sh (`${TMPDIR:-/tmp}`), so both sides agree on where
    # the marker lives even when TEMP/TMP are set — tempfile.gettempdir() would not.
    return Path(os.environ.get("TMPDIR") or "/tmp") / "skidl-skills" / f"{session_id}.start"


def epoch(iso: str | None) -> float | None:
    if not iso:
        return None
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def main() -> int:
    try:
        data = json.load(sys.stdin)
    except (json.JSONDecodeError, ValueError):
        data = {}
    root = Path(data.get("cwd") or ".")
    state_file = root / "pipeline_state.json"
    if not state_file.is_file():
        return 0
    try:
        state = json.loads(state_file.read_text())
    except (OSError, json.JSONDecodeError):
        return 0

    circuits = [p for p in (root / "circuits").rglob("*.py") if "__pycache__" not in p.parts]
    if not circuits:
        return 0
    newest = max(p.stat().st_mtime for p in circuits)

    erc = state.get("erc_status") or {}
    last_run = epoch(erc.get("last_run"))

    marker = marker_path(data.get("session_id", ""))
    if marker.is_file():
        touched_this_session = newest > marker.stat().st_mtime
    else:
        # No marker (plugin enabled mid-session): fall back to "changed since the last
        # recorded ERC run", and if there is none, assume it was touched.
        touched_this_session = newest > last_run if last_run else True

    unverified = (not erc.get("pass")) or (last_run is not None and newest > last_run)
    if touched_this_session and unverified:
        print(json.dumps({"systemMessage": WARNING}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
