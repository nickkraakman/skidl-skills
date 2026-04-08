#!/usr/bin/env python3
"""Generate KiCad design rules (.kicad_dru) from SKiDL circuit voltage domains.

Parses architecture/net_plan.md to classify nets into voltage domains, then
generates clearance, trace width, and via rules for each domain pair. Also
outputs a net-class assignment guide for KiCad Board Setup.

Usage:
    python generate-design-rules.py [options]
    python generate-design-rules.py --circuit hv_cap_discharge
    python generate-design-rules.py --net-plan architecture/net_plan.md
    python generate-design-rules.py --config design_rules_config.json

Output:
    outputs/<circuit>_design_rules.kicad_dru
    outputs/<circuit>_netclass_guide.md
"""
import argparse
import json
import pathlib
import re
import sys
from dataclasses import dataclass, field
from typing import Optional


# ── Default domain rule profiles ──────────────────────────────────────
# Clearances in mm, based on IPC-2221B Table 6.1 (B1-B4 material groups)

DEFAULT_DOMAINS = {
    "HV": {
        "description": "High-voltage nets (>1kV)",
        "color": "rgb(255, 0, 0)",
        "track_width": 1.0,
        "via_diameter": 1.2,
        "via_drill": 0.6,
        "internal_clearance": 1.0,
    },
    "HV-ISO": {
        "description": "HV-isolated domain (gate drive, Kelvin sense)",
        "color": "rgb(255, 165, 0)",
        "track_width": 0.5,
        "via_diameter": 0.8,
        "via_drill": 0.4,
        "internal_clearance": 0.5,
    },
    "LV": {
        "description": "Low-voltage domain (<50V)",
        "color": "rgb(0, 128, 0)",
        "track_width": 0.25,
        "via_diameter": 0.6,
        "via_drill": 0.3,
        "internal_clearance": 0.2,
    },
}

# Cross-domain clearances (mm) — keys are sorted tuple of domain names
DEFAULT_CROSS_CLEARANCES = {
    ("HV", "LV"): 12.5,       # IPC-2221 for 2.5kV working voltage
    ("HV", "HV-ISO"): 5.0,    # Isolation barrier (gate drive referenced to HV_GND)
    ("HV-ISO", "LV"): 5.0,    # Isolation barrier (ADuM4146 / MGJ6 boundary)
}


@dataclass
class NetDomain:
    """A net and its voltage domain assignment."""
    name: str
    domain: str
    voltage: str = ""
    net_type: str = ""  # Power, Signal


@dataclass
class DomainProfile:
    """Design rule profile for a voltage domain."""
    name: str
    description: str
    color: str
    track_width: float
    via_diameter: float
    via_drill: float
    internal_clearance: float


@dataclass
class DesignRulesConfig:
    """Complete design rules configuration."""
    circuit_name: str
    domains: dict[str, DomainProfile] = field(default_factory=dict)
    nets: list[NetDomain] = field(default_factory=list)
    cross_clearances: dict[tuple, float] = field(default_factory=dict)
    board_thickness: float = 1.6
    copper_weight: str = "1oz"
    fab: str = "JLCPCB"
    min_trace: float = 0.127       # JLCPCB 2-layer minimum
    min_clearance: float = 0.127   # JLCPCB 2-layer minimum
    min_drill: float = 0.2         # JLCPCB minimum drill


def parse_net_plan(net_plan_path: pathlib.Path) -> list[NetDomain]:
    """Parse architecture/net_plan.md to extract nets and their domains."""
    nets = []
    text = net_plan_path.read_text()

    # Match markdown table rows: | NetName | Type | Voltage | Domain | ... |
    # Power nets table has 5+ columns with voltage
    power_pattern = re.compile(
        r'^\|\s*(\w+)\s*\|\s*([\w\s]+?)\s*\|\s*([^|]+?)\s*\|\s*(\S+)\s*\|',
        re.MULTILINE,
    )
    # Signal nets table has 4+ columns without voltage
    signal_pattern = re.compile(
        r'^\|\s*(\w+)\s*\|\s*Signal[^|]*\|\s*(\S+)\s*\|',
        re.MULTILINE,
    )

    for m in power_pattern.finditer(text):
        name, net_type, voltage, domain = m.groups()
        net_type = net_type.strip()
        # Skip table header rows
        if name in ("Net", "Net Name", "---", "----") or name.startswith("-"):
            continue
        if net_type.startswith("-") or domain.startswith("-"):
            continue
        nets.append(NetDomain(
            name=name.strip(),
            domain=domain.strip(),
            voltage=voltage.strip(),
            net_type=net_type.strip(),
        ))

    for m in signal_pattern.finditer(text):
        name, domain = m.groups()
        if name in ("Net", "Net Name", "---", "----") or name.startswith("-"):
            continue
        if domain.startswith("-"):
            continue
        nets.append(NetDomain(
            name=name.strip(),
            domain=domain.strip(),
            net_type="Signal",
        ))

    return nets


def parse_circuit_nets(circuit_path: pathlib.Path) -> list[str]:
    """Extract Net('name') declarations from SKiDL circuit files."""
    net_names = []
    files = sorted(circuit_path.glob("**/*.py")) if circuit_path.is_dir() else [circuit_path]
    for f in files:
        try:
            text = f.read_text()
        except (OSError, UnicodeDecodeError):
            continue
        for m in re.finditer(r"""Net\(\s*['"](\w+)['"]\s*\)""", text):
            name = m.group(1)
            if name not in net_names:
                net_names.append(name)
    return net_names


def load_config(config_path: pathlib.Path) -> dict:
    """Load optional JSON config overriding defaults."""
    with open(config_path) as f:
        return json.load(f)


def build_config(
    circuit_name: str,
    nets: list[NetDomain],
    overrides: Optional[dict] = None,
) -> DesignRulesConfig:
    """Build a complete design rules config from parsed nets + defaults."""
    cfg = DesignRulesConfig(circuit_name=circuit_name)

    # Build domain profiles
    domains_src = dict(DEFAULT_DOMAINS)
    if overrides and "domains" in overrides:
        for k, v in overrides["domains"].items():
            if k in domains_src:
                domains_src[k].update(v)
            else:
                domains_src[k] = v

    for name, d in domains_src.items():
        cfg.domains[name] = DomainProfile(name=name, **d)

    cfg.nets = nets
    cfg.cross_clearances = dict(DEFAULT_CROSS_CLEARANCES)

    if overrides:
        if "cross_clearances" in overrides:
            for pair, val in overrides["cross_clearances"].items():
                domains = tuple(sorted(pair.split(":")))
                cfg.cross_clearances[domains] = val
        for key in ("board_thickness", "copper_weight", "fab", "min_trace", "min_clearance", "min_drill"):
            if key in overrides:
                setattr(cfg, key, overrides[key])

    return cfg


def nets_for_domain(nets: list[NetDomain], domain: str) -> list[str]:
    """Return net names belonging to a domain."""
    return [n.name for n in nets if n.domain == domain]


def net_match_condition(net_names: list[str], obj: str = "A") -> str:
    """Build a DRU condition string matching any of the given net names."""
    if not net_names:
        return "false"
    parts = [f"{obj}.NetName == '{n}'" for n in net_names]
    return " || ".join(parts)


def generate_kicad_dru(cfg: DesignRulesConfig) -> str:
    """Generate a .kicad_dru file content string."""
    lines = ["(version 1)", ""]
    lines.append(f"# Auto-generated design rules for: {cfg.circuit_name}")
    lines.append(f"# Fab: {cfg.fab} | Board: {cfg.board_thickness}mm | Cu: {cfg.copper_weight}")
    lines.append(f"# Domains: {', '.join(cfg.domains.keys())}")
    lines.append("")

    # ── Fab baseline rules ────────────────────────────────────────────
    lines.append("# ═══════════════════════════════════════════════════════")
    lines.append(f"# Fab Baseline ({cfg.fab})")
    lines.append("# ═══════════════════════════════════════════════════════")
    lines.append("")
    lines.append(f'(rule "Fab minimum clearance"')
    lines.append(f"  (constraint clearance (min {cfg.min_clearance}mm))")
    lines.append(f'  (condition "A.Type == \'track\' || A.Type == \'via\' || A.Type == \'pad\'"))')
    lines.append("")
    lines.append(f'(rule "Fab minimum trace width"')
    lines.append(f"  (constraint track_width (min {cfg.min_trace}mm))")
    lines.append(f'  (condition "A.Type == \'track\'"))')
    lines.append("")
    lines.append(f'(rule "Fab minimum drill"')
    lines.append(f"  (constraint hole_size (min {cfg.min_drill}mm))")
    lines.append(f'  (condition "A.isPlated()"))')
    lines.append("")

    # ── Per-domain internal rules ─────────────────────────────────────
    for domain_name, profile in cfg.domains.items():
        domain_nets = nets_for_domain(cfg.nets, domain_name)
        if not domain_nets:
            continue

        lines.append("# ═══════════════════════════════════════════════════════")
        lines.append(f"# Domain: {domain_name} — {profile.description}")
        lines.append(f"# Nets: {', '.join(domain_nets)}")
        lines.append("# ═══════════════════════════════════════════════════════")
        lines.append("")

        a_cond = net_match_condition(domain_nets, "A")

        # Minimum trace width for this domain
        lines.append(f'(rule "{domain_name} minimum trace width"')
        lines.append(f"  (constraint track_width (min {profile.track_width}mm))")
        lines.append(f'  (condition "{a_cond}"))')
        lines.append("")

        # Via size for this domain
        lines.append(f'(rule "{domain_name} minimum via size"')
        lines.append(f"  (constraint via_diameter (min {profile.via_diameter}mm))")
        lines.append(f'  (condition "{a_cond}"))')
        lines.append("")

        lines.append(f'(rule "{domain_name} minimum via drill"')
        lines.append(f"  (constraint hole_size (min {profile.via_drill}mm))")
        lines.append(f'  (condition "{a_cond} && A.Type == \'via\'"))')
        lines.append("")

        # Internal clearance (same-domain, different nets)
        if len(domain_nets) > 1:
            b_cond = net_match_condition(domain_nets, "B")
            lines.append(f'(rule "{domain_name} internal clearance"')
            lines.append(f"  (constraint clearance (min {profile.internal_clearance}mm))")
            lines.append(f'  (condition "({a_cond}) && ({b_cond}) && A.Net != B.Net"))')
            lines.append("")

    # ── Cross-domain clearance rules ──────────────────────────────────
    lines.append("# ═══════════════════════════════════════════════════════")
    lines.append("# Cross-Domain Isolation Clearances")
    lines.append("# ═══════════════════════════════════════════════════════")
    lines.append("")

    for (dom_a, dom_b), clearance in sorted(cfg.cross_clearances.items()):
        nets_a = nets_for_domain(cfg.nets, dom_a)
        nets_b = nets_for_domain(cfg.nets, dom_b)
        if not nets_a or not nets_b:
            continue

        a_cond = net_match_condition(nets_a, "A")
        b_cond = net_match_condition(nets_b, "B")

        rule_name = f"{dom_a} to {dom_b} isolation clearance ({clearance}mm)"
        lines.append(f'(rule "{rule_name}"')
        lines.append(f"  (severity error)")
        lines.append(f"  (constraint clearance (min {clearance}mm))")
        lines.append(f'  (condition "({a_cond}) && ({b_cond})"))')
        lines.append("")

        # Also match the reverse direction (B in dom_a, A in dom_b)
        a_cond_rev = net_match_condition(nets_b, "A")
        b_cond_rev = net_match_condition(nets_a, "B")
        lines.append(f'(rule "{dom_b} to {dom_a} isolation clearance ({clearance}mm)"')
        lines.append(f"  (severity error)")
        lines.append(f"  (constraint clearance (min {clearance}mm))")
        lines.append(f'  (condition "({a_cond_rev}) && ({b_cond_rev})"))')
        lines.append("")

    # ── Physical clearance for isolation slots ────────────────────────
    # If HV domains exist, add a reminder rule for board edge clearance
    hv_nets = nets_for_domain(cfg.nets, "HV")
    if hv_nets:
        lines.append("# ═══════════════════════════════════════════════════════")
        lines.append("# Board Edge / Slot Clearance (HV safety)")
        lines.append("# ═══════════════════════════════════════════════════════")
        lines.append("")
        a_cond = net_match_condition(hv_nets, "A")
        lines.append(f'(rule "HV nets board edge clearance"')
        lines.append(f"  (severity error)")
        lines.append(f"  (constraint edge_clearance (min 2.0mm))")
        lines.append(f'  (condition "{a_cond}"))')
        lines.append("")

    return "\n".join(lines) + "\n"


def generate_netclass_guide(cfg: DesignRulesConfig) -> str:
    """Generate a markdown guide for KiCad Board Setup net class assignment."""
    lines = []
    lines.append(f"# Net Class Assignment Guide: {cfg.circuit_name}")
    lines.append("")
    lines.append("Import these net classes in **KiCad PCB Editor → File → Board Setup → Net Classes**.")
    lines.append("Then assign each net to its class in the **Net Class Assignments** table.")
    lines.append("")
    lines.append("## Net Classes to Create")
    lines.append("")
    lines.append("| Net Class | Clearance (mm) | Track Width (mm) | Via Dia (mm) | Via Drill (mm) | Color |")
    lines.append("|-----------|---------------|-------------------|-------------|----------------|-------|")

    for name, profile in cfg.domains.items():
        domain_nets = nets_for_domain(cfg.nets, name)
        if not domain_nets:
            continue
        lines.append(
            f"| {name} | {profile.internal_clearance} | {profile.track_width} "
            f"| {profile.via_diameter} | {profile.via_drill} | {profile.color} |"
        )

    lines.append("")
    lines.append("## Net → Class Assignments")
    lines.append("")
    lines.append("| Net Name | Class | Voltage | Type |")
    lines.append("|----------|-------|---------|------|")
    for net in sorted(cfg.nets, key=lambda n: (n.domain, n.name)):
        lines.append(f"| {net.name} | {net.domain} | {net.voltage or '—'} | {net.net_type or '—'} |")

    lines.append("")
    lines.append("## Cross-Domain Clearances (enforced by .kicad_dru)")
    lines.append("")
    lines.append("| Domain A | Domain B | Min Clearance (mm) | Basis |")
    lines.append("|----------|----------|--------------------|-------|")
    for (dom_a, dom_b), clearance in sorted(cfg.cross_clearances.items()):
        basis = "IPC-2221" if clearance >= 10 else "Isolation barrier"
        lines.append(f"| {dom_a} | {dom_b} | {clearance} | {basis} |")

    lines.append("")
    lines.append("## PCB Layout Notes")
    lines.append("")
    lines.append("- **Routed slot** required between HV and LV zones (minimum 1.0mm width)")
    lines.append("- **No traces** may cross the isolation boundary on any copper layer")
    lines.append(f"- **Board thickness:** {cfg.board_thickness}mm | **Copper:** {cfg.copper_weight}")
    lines.append(f"- **Fab minimum trace/space:** {cfg.min_trace}mm / {cfg.min_clearance}mm")
    lines.append("- Use **Freerouting** only for LV-domain signal traces")
    lines.append("- Manually route all HV and HV-ISO power traces")
    lines.append("")

    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(
        description="Generate KiCad design rules from SKiDL circuit voltage domains"
    )
    parser.add_argument(
        "--circuit", "-c",
        help="Circuit name (looks for circuits/<name>/ or circuits/<name>.py)",
    )
    parser.add_argument(
        "--net-plan", "-n",
        help="Path to net_plan.md (default: architecture/net_plan.md)",
    )
    parser.add_argument(
        "--config",
        help="Optional JSON config file overriding domain defaults",
    )
    parser.add_argument(
        "--output-dir", "-o",
        default="outputs",
        help="Output directory (default: outputs/)",
    )
    args = parser.parse_args()

    # Resolve paths
    cwd = pathlib.Path.cwd()

    # Find net plan
    if args.net_plan:
        net_plan_path = pathlib.Path(args.net_plan)
    else:
        net_plan_path = cwd / "architecture" / "net_plan.md"

    if not net_plan_path.exists():
        print(f"Error: net plan not found at {net_plan_path}")
        print("Provide --net-plan or ensure architecture/net_plan.md exists")
        sys.exit(1)

    # Determine circuit name
    if args.circuit:
        circuit_name = args.circuit
    else:
        # Try to infer from pipeline_state.json
        pipeline = cwd / "pipeline_state.json"
        if pipeline.exists():
            try:
                state = json.loads(pipeline.read_text())
                circuit_name = state.get("circuit_name", "circuit")
            except (json.JSONDecodeError, KeyError):
                circuit_name = "circuit"
        else:
            circuit_name = "circuit"

    # Parse nets from net plan
    nets = parse_net_plan(net_plan_path)
    if not nets:
        print(f"Warning: no nets parsed from {net_plan_path}")
        print("Falling back to circuit file parsing...")
        # Try to find circuit files
        circuit_path = cwd / "circuits" / circuit_name
        if not circuit_path.exists():
            circuit_path = cwd / "circuits" / f"{circuit_name}.py"
        if circuit_path.exists():
            net_names = parse_circuit_nets(circuit_path)
            print(f"Found {len(net_names)} nets in circuit files: {', '.join(net_names)}")
            print("Cannot determine voltage domains from code alone.")
            print("Create architecture/net_plan.md or provide --config with domain assignments.")
            sys.exit(1)
        else:
            print(f"No circuit found at circuits/{circuit_name}[.py]")
            sys.exit(1)

    # Load optional config overrides
    overrides = None
    if args.config:
        config_path = pathlib.Path(args.config)
        if config_path.exists():
            overrides = load_config(config_path)
        else:
            print(f"Warning: config file {config_path} not found, using defaults")

    # Build full configuration
    cfg = build_config(circuit_name, nets, overrides)

    # Report what we found
    domains_found = set(n.domain for n in nets)
    print(f"Circuit: {circuit_name}")
    print(f"Net plan: {net_plan_path}")
    print(f"Domains: {', '.join(sorted(domains_found))}")
    print(f"Nets: {len(nets)} total")
    for domain in sorted(domains_found):
        domain_nets = nets_for_domain(nets, domain)
        print(f"  {domain}: {', '.join(domain_nets)}")

    # Generate outputs
    out_dir = pathlib.Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    dru_content = generate_kicad_dru(cfg)
    dru_path = out_dir / f"{circuit_name}_design_rules.kicad_dru"
    dru_path.write_text(dru_content)
    print(f"\n✓ Design rules: {dru_path}")

    guide_content = generate_netclass_guide(cfg)
    guide_path = out_dir / f"{circuit_name}_netclass_guide.md"
    guide_path.write_text(guide_content)
    print(f"✓ Net class guide: {guide_path}")

    # Summary of cross-domain clearances
    print("\nCross-domain clearances enforced:")
    for (dom_a, dom_b), clearance in sorted(cfg.cross_clearances.items()):
        if nets_for_domain(nets, dom_a) and nets_for_domain(nets, dom_b):
            print(f"  {dom_a} ↔ {dom_b}: {clearance}mm")

    print(f"\nTo use in KiCad:")
    print(f"  1. Import netlist: File → Import Netlist → {circuit_name}.net")
    print(f"  2. Copy {dru_path.name} to your KiCad project directory")
    print(f"  3. Set up net classes per {guide_path.name}")
    print(f"  4. Board Setup → Design Rules → Custom Rules loads the .kicad_dru automatically")


if __name__ == "__main__":
    main()
