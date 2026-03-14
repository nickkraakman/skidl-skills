---
description: SKiDL syntax reference for part instantiation, nets, subcircuits, and output commands
paths: 
    - "**/*.py"
alwaysApply: false
---

# SKiDL Syntax Reference
 
```python
from skidl import *  # required in every file
```
 
## Parts
 
```python
R1 = Part('Device', 'R', value='10k', footprint='Resistor_SMD:R_0603_1608Metric')
 
R_t = Part('Device', 'R', dest=TEMPLATE)   # template — not added to circuit
R2, R3 = R_t(2, value='4.7k', footprint='Resistor_SMD:R_0603_1608Metric')
```
 
## Nets & Connections
 
**`+=` is the only way to connect.** Never use `=` for connections.
 
```python
GND  = Net('GND')      # UPPERCASE for power rails
V3V3 = Net('V3V3')
sig  = Net('txData')   # camelCase for signals
 
V3V3 += R1[1]
R1[2] += R2[1]                       # pin-to-pin creates implicit net
U1['VCC', 'GND'] += V3V3, GND        # multi-pin shorthand
V3V3.drive = POWER                   # required on supply nets to pass ERC
```
 
Pin access: `part[1]`, `part['VDD']`, `part['GP0 GP1']`, `part[2:4]` (slices are **inclusive** on both ends).
 
## Buses
 
```python
data_bus = Bus('DATA', 8)            # nets DATA0..DATA7
part['DQ[0:7]'] += data_bus          # connect all 8 lines
data_bus[3:0]                        # reverse slice
```
 
## Series / Parallel Networks
 
```python
VCC & R1 & R2 & GND                 # series
VCC & (R1 | R2) & GND               # parallel
VCC & R1 & outp & Q1['C,E'] & GND   # named tap point inside network
inp & tee(C1 & GND) & L1 & outp     # tee junction
```
 
## Subcircuits
 
```python
# Method 1 — decorator (reusable, returns Interface)
@SubCircuit
def ldo(vin, vout, gnd):
    Reg = Part('Regulator_Linear', 'AMS1117-3.3', footprint='Package_TO_SOT_SMD:SOT-223-3_TabPin2')
    C_in, C_out = Part('Device', 'C', dest=TEMPLATE)(2, value=['100nF', '10uF'])
    vin & Reg['VI'] & C_in & gnd
    vout & Reg['VO'] & C_out & gnd
    return Interface(vin=Reg['VI'], vout=Reg['VO'], gnd=Reg['GND'])
 
# Method 2 — subclass (OO style)
class Ldo(SubCircuit):
    def __init__(self):
        self.initialize()            # do NOT call super().__init__()
        Reg = Part('Regulator_Linear', 'AMS1117-3.3')
        self.vin  = Reg['VI']
        self.vout = Reg['VO']
        self.gnd  = Reg['GND']
        self.finalize()              # required
 
# Method 3 — context manager (one-off grouping, not reusable)
with SubCircuit('power'):
    Reg = Part('Regulator_Linear', 'AMS1117-3.3')
    V12 & Reg['VI'] & GND
```
 
## ERC & No-Connects
 
```python
Pic[:] += NC          # mark all pins no-connect first…
Pic['VDD'] += V3V3    # …then connect the ones you use (auto-removed from NC)
GND.do_erc = False    # silence a specific net
U1.do_erc = False     # silence all pins on a part
```
 
## Output
 
```python
if __name__ == '__main__':
    ERC()               # fix all errors before proceeding
    generate_netlist()  # → <script_name>.net
    generate_xml()      # → <script_name>.xml  (BOM tools)
    generate_pcb()      # → <script_name>.kicad_pcb  (requires KiCad)
```
 
## Common Pitfalls
 
- `=` rebinds Python variables — **only `+=` makes connections**
- `dest=TEMPLATE` parts are excluded from the netlist until copied
- SKiDL slices `[2:4]` include both endpoints (unlike Python's `[2:4]`)
- `SubCircuit` subclasses: call `self.initialize()` / `self.finalize()`, never `super().__init__()`
- Supply nets need `.drive = POWER` to avoid `Insufficient drive` ERC errors
- Intentional no-connects use `NC` (the net object), not `NC`