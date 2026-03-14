---
name: find-part
description: >
  Ad-hoc part search skill. Primary: pcbparts MCP (live JLCPCB stock & KiCad data).
  Fallback: skidl-part-search command (SKiDL CLI). Auto-loaded for any part search, BOM, or IC selection task.
---

**How to use (invoke via /skidl-ee:find-part or let agents call it):**

For any query (MPN or description, e.g. "3.3V LDO 500mA SOT-23-5"):

1. **Preferred — pcbparts MCP** (real-time stock, pricing, JLCPCB tier):
   - Description search: `mcp__pcbparts__jlc_search`
   - Exact LCSC#/MPN: `mcp__pcbparts__jlc_get_part`
   - Stock check: `mcp__pcbparts__jlc_stock_check`
   - Cross-ref: `mcp__pcbparts__digikey_get_part`, `mcp__pcbparts__mouser_get_part`
   - KiCad symbol + footprint: `mcp__pcbparts__cse_get_kicad`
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

Output format for any search result:
`MPN | LCSC# | Stock | Unit Price | Package | JLCPCB Tier | KiCad Footprint | Notes`

## Sourcing Strategy & Rules (always apply these)

### Tier priority (cost & reliability order):

- Basic → use whenever possible
- Preferred → strongly preferred for production
- Extended → only if no alternative (adds manual placement surcharge)

### Mandatory checks (red-flag anything that fails):

- Stock > 100 units (warn if < 500)
- Correct voltage/current/package ratings
- Only one supplier → flag single-source
- Not EOL / NRND
- SMD package preference for passives: 0402 > 0603 > 0805 > 1206

### When architect gives candidate MPNs:

- Run the search tools above on each
- Lock in the best JLCPCB Basic/Preferred option
- Retrieve exact KiCad footprint immediately
- Flag any risk in Notes column

### Decision heuristics:

- Jellybean passives/resistors/caps → always cheapest Basic part that meets spec
- Critical ICs (MCU, regulator, ADC) → prefer Preferred tier + second-source check
- Automotive/regulated designs → AEC-Q100/Q200 when required