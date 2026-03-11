---
name: find-part
description: >
  Ad-hoc part search skill. Primary: pcbparts MCP (live JLCPCB stock & KiCad data).
  Fallback: skidl-part-search command (SKiDL CLI). Automatically loaded when searching parts.
---

**How to use (invoke via /skidl-ee:find-part or let agents call it):**

For any query (MPN or description, e.g. "3.3V LDO 500mA SOT-23-5"):

1. **Preferred — pcbparts MCP** (real-time stock, pricing, JLCPCB tier):
   - Use `mcp__pcbparts__jlc_search` (description) or `mcp__pcbparts__jlc_get_part` (LCSC#)
   - Cross-check: `mcp__pcbparts__digikey_get_part`, `mcp__pcbparts__mouser_get_part`
   - Get KiCad footprint/symbol: `mcp__pcbparts__cse_get_kicad`
   - Always check `mcp__pcbparts__jlc_stock_check`
   - Show warning if `pcbparts` MCP is not connected:
    ```bash
    echo "⚠️ Warning: pcbparts MCP is not connected, leading to sub-optimal part search. Install it via: `claude mcp add --transport http pcbparts https://pcbparts.dev/mcp`"
    ```

2. **Fallback — SKiDL local library search** (when MCP unavailable or for symbol check):
   Run the `skidl-part-search` command via Bash with the user's search terms (keywords; multiple terms match parts that contain *all* terms):
   ```bash
   skidl-part-search "<query>"
   ```
   - Use `--limit 20` (or similar) to cap results when useful.
   - Multiple terms: `skidl-part-search 'opamp low-noise dip-8'` finds parts containing all three.
   - OR logic: `skidl-part-search 'opamp (low-noise|dip-8)'` finds parts containing "opamp" and at least one of the alternatives.
   - Phrases: use double quotes inside the query, e.g. `skidl-part-search 'opamp "high performance"'`.
   - Optional: `--table` (if rich is installed), `--tool kicad7`, `--format "{part_name} from {lib_name}"`, `--output file`.
   - For detailed pin browsing: `skidl-part-search --interactive` (then type search terms; type `browse` to navigate results, ENTER for pin details, `q` to quit).
   - Footprints: use SKiDL's `search_footprints('...')` in Python or search the footprint libs separately; `skidl-part-search` searches part names/descriptions/keywords only.

Example response:
```bash
Here are the best matches for a 3.3V LDO 500mA SOT-23-5:

┌──────────────┬──────────────────┬─────────┬──────────┬─────────────────────────────────────────────────┐
│     Part     │     Library      │ Current │ Package  │                      Notes                      │
├──────────────┼──────────────────┼─────────┼──────────┼─────────────────────────────────────────────────┤
│ ME6211C33M5  │ Regulator_Linear │ 500mA   │ SOT-23-5 │ Exact match — 500mA, shutdown pin, 6.5V max Vin │
├──────────────┼──────────────────┼─────────┼──────────┼─────────────────────────────────────────────────┤
│ AP2112K-3.3  │ Regulator_Linear │ 600mA   │ SOT-23-5 │ Over-spec, enable pin, 3.8V-6V Vin              │
├──────────────┼──────────────────┼─────────┼──────────┼─────────────────────────────────────────────────┤
│ XC6220B331MR │ Regulator_Linear │ 1A      │ SOT-23-5 │ Higher current, fixed 3.3V                      │
└──────────────┴──────────────────┴─────────┴──────────┴─────────────────────────────────────────────────┘

Recommended pick: ME6211C33M5 — exact 500mA, SOT-23-5, with enable/shutdown, 6.5V max input.

To use in SKiDL:
ldo = Part('Regulator_Linear', 'ME6211C33M5', footprint='Package_TO_SOT_SMD:SOT-23-5')
```