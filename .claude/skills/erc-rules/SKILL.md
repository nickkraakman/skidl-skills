---
name: erc-rules
description: >
  Full SKiDL ERC interpretation guide + fix patterns. Auto-loaded for any ERC run or review.
---

# SKiDL ERC Rules (Non-negotiable)

**Drive strength order** (PWR > OUT > BIDIR > TRI > OC > IN > NC)

**Must-fix errors**
- Output-to-output conflict (two OUT pins on same net)
- Floating input on active IC
- Power pin conflict
- Unconnected pin on IC (unless NC())

**Common false positives & fixes**
- Open-drain needs external pull-up → add resistor or `erc_assert()`
- Multi-driver bus (I2C, SPI) → expected

**Mandatory decoupling**
Every IC VCC pin → 100nF minimum (name `C_DECOUP_*`)

**Intentional NC**
```python
U1['NC1', 'NC2'] += NC()
```

**Suppression**
```python
erc_assert("expected open-drain", net)
```

**ERC run pattern**
```python
if __name__ == "__main__":
    # ... circuit ...
    ERC()
```

**Summary line you must produce:**
`"X errors, Y warnings, Z notes. Circuit is [PASS/FAIL]."`

Never declare a circuit ready until errors == 0.