---
name: skidl-syntax
description: >-
  Complete SKiDL v2.x API reference covering part instantiation, net connections,
  buses, subcircuits, power symbols, and netlist/BOM generation. Use when writing
  SKiDL circuit code, debugging SKiDL errors, reviewing circuit .py files, or
  any time exact SKiDL syntax or idioms are needed.
---

# SKiDL Core Reference (v2.x)

## When to use
- Writing or editing any `circuits/*.py` file
- Debugging SKiDL runtime errors
- Reviewing circuit code for style or correctness

## Procedure

**Every file must start with:**
```python
from skidl import *
```

### Part Instantiation

```python
R1 = Part('Device', 'R', value='10k', footprint='Resistor_SMD:R_0603_1608Metric', ref='R1')
# TEMPLATE for multiples:
R_template = Part('Device', 'R', dest=TEMPLATE)
R2 = R_template(value='4.7k', footprint=...)
```

### Nets & Connections

```python
GND = Net('GND')        # Global ground — UPPERCASE power rails
V3V3 = Net('V3V3')
net_tx = Net('txData')  # camelCase signals

R1[1] += V3V3
R1[2] += net_tx
U1['VCC', 'GND'] += V3V3, GND  # multi-pin shorthand
```

### Buses

```python
data_bus = Bus('DATA', 8)
data_bus[0:3] += some_pins
```

### Subcircuits

```python
@subcircuit
def ldo_regulator(vin, vout, gnd):
    """3.3V LDO with decoupling"""
    reg = Part('Regulator_Linear', 'AMS1117-3.3', footprint=...)
    reg[1] += vin
    reg[2] += vout
    reg[3] += gnd
```

### Power Symbols

```python
Part('power', '+3V3', footprint='power:+3V3')  # or use Net()
```

### Output Commands

```python
ERC()               # Runs all ERC checks — must pass before export
generate_netlist()  # Writes outputs/<circuit_name>.net
generate_xml()      # Writes outputs/<circuit_name>_bom.xml
```

## Common Pitfalls

- Always assign `footprint=` before generating a netlist
- Never leave IC pins unconnected → use `NC()`
- Always call `ERC()` inside `if __name__ == "__main__"`
- Use `lib_search('555')` to explore available library parts

## Validation

- All parts have `ref`, `value`, and `footprint` set
- Power nets are UPPERCASE; signal nets are camelCase
- `ERC()` call present in `__main__` block
