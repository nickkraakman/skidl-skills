---
description: SKiDL coding conventions, syntax reference, ERC rules, and footprint validation
paths: 
    - "**/*.py"
alwaysApply: false
---

# SKiDL Conventions

- Always `from skidl import *` at the top
- Use `dest=TEMPLATE` (not `TEMPLATE`) for parts instantiated multiple times
- Net naming: UPPERCASE for power rails (`VCC`, `GND`, `V3V3`), camelCase for signals (`txData`, `csBar`)
- Supply nets require `.drive = POWER` to pass ERC
- Always assign `ref`, `value`, and `footprint` on every Part before generating a netlist
- Footprints: KiCad format — `'Library.pretty:Footprint_Name'`
- `+=` is the only connection operator — never use `=` for net connections
- SKiDL slices `[2:4]` are **inclusive on both ends** (unlike Python)
- Group functional blocks into `@SubCircuit` decorated functions with docstrings
- Use `TEMPLATE` copies for repeated passives; never duplicate Part definitions
- Every `@SubCircuit` gets a docstring: purpose, inputs/outputs, assumptions
- Comment each section with the architecture block or net-plan row it implements
- Decoupling: 100 nF + 10 µF per IC VCC pin, named `C_DECOUP_<IC_REF>`
- Take MPNs, values, and footprint strings from `sourcing/sourced_bom.md` verbatim —
  never invent a footprint and never hard-code a value that belongs in the BOM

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
 
## Cross-File SubCircuits (Modular Mode)

For circuits with >3 blocks, each block lives in its own file within a package directory:

```python
# circuits/my_circuit/power_input.py
from skidl import *

@SubCircuit
def power_input(vin, hv_plus, gnd):
    """Power input stage with reverse polarity protection."""
    D1 = Part('Device', 'D_Schottky', ref='D1', value='SS34',
              footprint='Diode_SMD:D_SMA')
    C_bulk = Part('Device', 'C_Polarized', ref='C1', value='100uF',
                  footprint='Capacitor_SMD:CP_Elec_6.3x7.7')
    vin += D1[1]
    D1[2] += hv_plus
    hv_plus += C_bulk[1]
    C_bulk[2] += gnd

# circuits/my_circuit/__main__.py
from skidl import *
from .power_input import power_input

VIN = Net('VIN'); VIN.drive = POWER
GND = Net('GND'); GND.drive = POWER
HV_PLUS = Net('HV_PLUS')

power_input(vin=VIN, hv_plus=HV_PLUS, gnd=GND, tag='power_input')

def _stabilize_tags():
    """Derive every untagged part's tag from its refdes (see "Stable netlists")."""
    for part in default_circuit.parts:
        if not getattr(part, 'tag', None):
            part.tag = part.ref

if __name__ == '__main__':
    _stabilize_tags()
    ERC()
    generate_netlist(file_='outputs/my_circuit.net')
    generate_xml(file_='outputs/my_circuit_bom.xml')
```

Run a modular circuit **as a module, from the project root**:
`python -m circuits.my_circuit`. Running the file (`python circuits/my_circuit/__main__.py`)
fails on the relative imports with "attempted relative import with no known parent
package". The full command, with KiCad paths, is in `rules/environment.md`.

Key rules for modular blocks:
- Block files: only `from skidl import *`, no cross-block imports
- No `ERC()`, `generate_netlist()`, or `__main__` in block files
- Function signature is dictated by the block manifest in `handoffs/02_architecture.md`
- Ref designators are pre-assigned per block (no collisions)
- Assembly file (`__main__.py`) creates all nets, calls all blocks, runs ERC
- A block instantiated more than once (e.g. one analog channel ×2) takes an instance
  argument and offsets its refdes by it — `ref=f'U{100*ch + 7}'` gives U107/U207 — so
  every instance has deterministic references. Otherwise SKiDL uniquifies collisions with
  `_1` suffixes (`U8_1`), which breaks the BOM-to-board mapping.

## Stable netlists

SKiDL derives each component's netlist UUID from its `tag`, and invents a **random** tag
when none is set, logging a "Missing tag" warning per part (445 in the measured run).
With random tags every regeneration produces a new netlist. KiCad's "update PCB from
schematic" then treats every part as new and discards placement and routing. Two things
make it reproducible:

- Pass `tag='<block_id>'` on every block call in `__main__.py` (`tag='afe_ch1'`,
  `tag='afe_ch2'` for repeated blocks).
- Call `_stabilize_tags()` (template above) before `ERC()`. It gives each untagged part
  its refdes as its tag.

Two runs of unchanged code then produce netlists that differ only in the `(date …)`
header line. Editing a block file also shifts the `SKiDL Line` field (source file:line)
of every part defined below the edit. That is metadata: component UUIDs, values and
connectivity are unchanged, and KiCad keeps placement.

## Exposed pads

A QFN/LFCSP footprint's exposed pad has its own pad number (e.g. `33` on a 32-pin part).
If the symbol has no pin with that number, the pad gets **no net** in the netlist: the
thermal and ground pad ends up unconnected on the board, and neither ERC nor the
footprint validator notices. Connect it (`U['EP'] += gnd`, or the supply the datasheet
names). Generated symbols must include it.

**Modular block file template:**
```python
"""<Block Name> — <one-line description>
Block from: architecture/block_diagram.md
Interface nets: VIN, VOUT, GND
"""
from skidl import *

@SubCircuit
def block_name(vin, vout, gnd):  # signature from block manifest
    """Docstring with Args."""
    # Parts, connections...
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

## ERC Rules (Non-negotiable)

- No floating pins on active ICs — use `NC` (the net object) for intentional no-connects: `U1['NC1'] += NC`
- No power pin conflicts (two `OUT` pins on the same net without isolation)
- Decoupling caps required on every IC VCC pin — 100 nF minimum, named `C_DECOUP_<IC_REF>`
- Pull-up/pull-down resistors required on all open-drain/open-collector pins
- `ERC()` must be called in `__main__` before `generate_netlist()`
- `generate_bom()` does not exist — use `generate_xml(file_='outputs/<name>_bom.xml')` instead
- "Insufficient drive current" warnings on power nets without `PWR_FLAG` are expected — not errors

## Footprint Validation (Non-negotiable)

- Every `footprint='Lib:Name'` string must resolve to an actual `.kicad_mod` file before netlist export
- Validation script: `python3 scripts/validate-footprints.py circuits/<name>.py` (or dir for modular)
  - Checks both KiCad system library and `footprints/` project-local library
  - Suggests close matches for typos/version differences
- Run automatically by the post-write hook; also run explicitly by erc-reviewer and design-review
- If a part has no standard KiCad footprint: generate one with `scripts/generate-footprint.py`
  - Provide pad positions/sizes from the datasheet mechanical drawing
  - Output goes to `footprints/<LibraryName>.pretty/<FootprintName>.kicad_mod`
  - Reference in SKiDL as `footprint='LibraryName:FootprintName'`
- Do NOT export a netlist until `validate-footprints.py` exits 0

## Common Pitfalls
 
- `=` rebinds Python variables — **only `+=` makes connections**
- `dest=TEMPLATE` parts are excluded from the netlist until copied
- SKiDL slices `[2:4]` include both endpoints (unlike Python's `[2:4]`)
- `SubCircuit` subclasses: call `self.initialize()` / `self.finalize()`, never `super().__init__()`
- Supply nets need `.drive = POWER` to avoid `Insufficient drive` ERC errors
- Intentional no-connects use `NC` (the net object), not `NC`
