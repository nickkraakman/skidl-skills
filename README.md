# SKiDL Skills Plugin for Claude Code

SKiDL Skills is a Claude Code plugin for AI-assisted KiCad PCB design using the SKiDL Python library.

## Why SKiDL Skills

Designing circuit boards is hard, especially for a hobbyist like me with no electrical engineering background. 

With the advent of AI, I was hoping these new tools would be able to help me build the PCBs of my dreams, but I was wrong...

LLMs (understandibly) suck at spatial reasoning, but luckily they are great at writing code!

[SKiDL](https://devbisme.github.io/skidl/) allows you to define electronic circuits using Python code, and my Claude Code plugin adds AI agents and skills on top of it to help you code your way to a full-fledged KiCad netlist.

This should get you 80% of the way to having a working PCB in your hands! 

What remains is parts placement and routing, which is actively being solved by [Seve Ibarluzea](https://blog.autorouting.com/) as we speak.

## What's included

`/new-circuit` drives the design pipeline from your main conversation — the requirements
interview and every approval gate happen there, so you are always talking to the driver
directly. The phases that don't need you run as sub-agents:

1. **Circuit Architect** — turns `SPEC.md` into block diagram, net plan, IC selection, skeleton BOM, and design risks
2. **Part Sourcer** — sources in-stock parts from suppliers and retrieves KiCad footprints
3. **Datasheet Librarian** — gathers specs and datasheets for the significant parts
4. **SKiDL Coder** — writes the circuit code for simple circuits (≤3 blocks)
5. **SKiDL Block Coder** — writes one sub-circuit of a complex circuit; runs in parallel with the others
6. **SKiDL Assembler** — wires completed sub-circuits into a runnable circuit package
7. **ERC Reviewer** — the independent gate: runs ERC, classifies every message, produces a PASS/FAIL report

Each phase hands off to the next through a file on disk, so `/clear` is safe at any approval
gate — resume with `/new-circuit`.

On top of that, you get:

- 4 skills (`/new-circuit`, `/design-review`, `/find-part`, `erc-rules`)
- 14 scripts (8 tools, 5 hook scripts, 1 shared module)
- 4 hooks (all deterministic scripts — no model calls)
- 6 rules

## Installation

To install the SKiDL Skills Claude Code plugin, run the following commands in a terminal:

```bash
claude plugin marketplace add nickkraakman/skidl-skills
claude plugin install skidl-skills@waveguide-marketplace
```

I also **highly** recommend you install the `pcbparts` MCP for improved part searching:

```bash
claude mcp add --transport http pcbparts https://pcbparts.dev/mcp
```

If you don't have KiCad and SKiDL setup yet, please follow these instructions if you're on Mac:

- Install Homebrew: `https://brew.sh/`
- Install Python: `brew install python`
- Install KiCad: `brew install kicad`
- Install npm: `brew install npm`
- Install netlistsvg: `npm install -g netlistsvg`
- Set the KICAD_SYMBOL_DIR environment variable: `export KICAD_SYMBOL_DIR=/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols`  # Or whatever your path to KiCad is
- Create a virtual environment: `python -m venv .venv`
- Activate the virtual environment: `source .venv/bin/activate`
- Install SKiDL inside the virtual environment: `pip install skidl`

For Windows, you might have to ask Claude to help you translate the above instructions to equivalents for your operating system.

## Usage example

We'll open claude code, and run the `/new-circuit` command. It takes over from there and guides you through the process, asking for approval at every stage.

```bash
claude
/new-circuit
```

> [!IMPORTANT]
> Claude is slow, and it will ask you for permission many times. Expect the process to take about 30 - 60 minutes from idea to netlist.

Here is an example of the files this plugin will create for you:

![Example SKiDL Skills Output](./public/skidl-skills-example-output.png)

And this is an example of a PCB netlist I created with this plugin (I placed the parts manually):

![Example SKiDL Skills PCB netlist](./public/skidl-skills-example-pcb-netlist.png)

## Updating

```bash
/plugin update skidl-skills
```

## Contributing

Contributing is easy and much appreciated:

1. Fork the repository
2. Make your changes
3. Create a branch
4. Submit a PR

Be sure to use the [Anthropic Best Practices](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices) as a guide.

## License

MIT License - see LICENSE file for details

## Community

- **Discussions**: https://github.com/nickkraakman/skidl-skills/discussions
- **Issues**: https://github.com/nickkraakman/skidl-skills/issues
