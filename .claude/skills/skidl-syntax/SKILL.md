---
name: skidl-syntax
description: >
  Complete SKiDL API reference and idiomatic usage. Auto-loaded for any coding, debugging, or review task.
---

# SKiDL Core Reference (v2.x)

**Always start every file:**
```python
from skidl import *
```

## Part Instantiation

```python
R1 = Part('Device', 'R', value='10k', footprint='Resistor_SMD:R_0603_1608Metric', ref='R1')
# TEMPLATE for multiples:
R_template = Part('Device', 'R', dest=TEMPLATE)
R2 = R_template(value='4.7k', footprint=...)
```

## Nets & connections

```python
GND = Net('GND')                    # Global ground
V3V3 = Net('V3V3')
net_tx = Net('txData')

R1[1] += V3V3
R1[2] += net_tx
# Or multi-pin:
U1['VCC', 'GND'] += V3V3, GND
```

## Buses

```python
data_bus = Bus('DATA', 8)
data_bus[0:3] += some_pins
```

## Subcircuits

```python
@subcircuit
def ldo_regulator(vin, vout, gnd):
    """3.3V LDO with decoupling"""
    reg = Part('Regulator_Linear', 'AMS1117-3.3', footprint=...)
    reg[1] += vin   # IN
    reg[2] += vout  # OUT
    reg[3] += gnd
    # caps etc.
    return vout
```

## Power symbols

```python
Part('power', '+3V3', footprint='power:+3V3')  # or use Net()
```

## Output commands

```python
ERC()  # Runs all ERC checks
generate_netlist()  # Writes to outputs/<circuit_name>.net
generate_xml()  # Creates outputs/<circuit_name>_bom.xml
```

## Common pitfalls

- Always assign `footprint=` before netlist
- Never leave IC pins unconnected → use `NC()`
- Use `ERC()` at end of __main__
- `lib_search('555')` to explore libraries

Invoke this skill anytime you need exact syntax.