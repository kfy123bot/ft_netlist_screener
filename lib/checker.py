from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
import re

from .netlist_db import DesignMetrics, Finding, LibDB, ModuleData, NetConn, NetlistDB, SpareSpec
from .utils import base_net_name


_OUTPUT_PORT_HINT = re.compile(r"^(Y|Z|Q|QN|O|OUT)", re.IGNORECASE)
_CLOCK_PORT_HINT = re.compile(r"(CLK|CK|CLOCK)", re.IGNORECASE)


@dataclass
class CheckConfig:
    max_fanout: int = 100
    max_block_size: int = 300000
    max_logic_level: int = 50
    skip_escape_char: bool = False
    ref_cell: str | None = None
    clock_roots: list[str] = field(default_factory=list)
    analog_libpins: list[str] = field(default_factory=list)
    max_name_length: int = 128
    spare_spec: SpareSpec | None = None


def _pin_dir(cell_pins: dict[str, str], port: str) -> str | None:
    if not port:
        return None
    return cell_pins.get(port)


def _fallback_dir(port: str) -> str:
    if _OUTPUT_PORT_HINT.search(port):
        return "output"
    return "input"


def _build_net_conn(module: ModuleData, libdb: LibDB) -> dict[str, NetConn]:
    conns = {n: NetConn() for n in module.nets}

    def ensure(net: str) -> NetConn:
        if net not in conns:
            conns[net] = NetConn()
        return conns[net]

    for port in module.ports.values():
        net = ensure(port.name)
        if port.direction == "input":
            net.drivers.add(f"port.{port.name}")
        elif port.direction == "output":
            net.loads.add(f"port.{port.name}")
        elif port.direction == "inout":
            net.drivers.add(f"port.{port.name}")
            net.loads.add(f"port.{port.name}")

    for assign in module.assigns:
        lhs = base_net_name(assign.lhs)
        rhs = base_net_name(assign.rhs)
        if lhs:
            ensure(lhs).drivers.add("assign")
        if rhs:
            ensure(rhs).loads.add(f"assign->{assign.lhs}")

    for inst in module.instances.values():
        cell = libdb.cells.get(inst.cell)
        for conn in inst.connections:
            if not conn.net:
                continue
            pin_dir = _pin_dir(cell.pins, conn.port) if cell else None
            if pin_dir is None:
                pin_dir = _fallback_dir(conn.port)

            net = ensure(conn.net)
            tag = f"{inst.name}.{conn.port or '?'}"
            if pin_dir == "input":
                net.loads.add(tag)
            elif pin_dir == "output":
                net.drivers.add(tag)
            elif pin_dir == "inout":
                net.loads.add(tag)
                net.drivers.add(tag)
            else:
                net.loads.add(tag)

    return conns


def _compute_eq_gates(
    module: ModuleData, libdb: LibDB, ref_cell_name: str | None
) -> dict[str, float]:
    result = {"macro": 0.0, "pad": 0.0, "standard": 0.0, "sequential": 0.0, "combinational": 0.0}
    if not ref_cell_name or ref_cell_name not in libdb.cells:
        return result
    ref_area = libdb.cells[ref_cell_name].area
    if not ref_area or ref_area <= 0:
        return result

    for inst in module.instances.values():
        cell = libdb.cells.get(inst.cell)
        if not cell or cell.area is None:
            continue
        eq = cell.area / ref_area
        if cell.lib_source == "mlib":
            result["macro"] += eq
        elif cell.lib_source == "iolib":
            result["pad"] += eq
        else:
            result["standard"] += eq
        if cell.is_sequential:
            result["sequential"] += eq
        else:
            result["combinational"] += eq
    return result


def _compute_leakage(module: ModuleData, libdb: LibDB) -> tuple[float, float]:
    total = 0.0
    for inst in module.instances.values():
        cell = libdb.cells.get(inst.cell)
        if cell and cell.leakage is not None:
            total += cell.leakage
    return total, total


def _count_cell_classes(
    module: ModuleData, libdb: LibDB
) -> tuple[int, int, int, int, int]:
    macro = pad = standard = sequential = combinational = 0
    for inst in module.instances.values():
        cell = libdb.cells.get(inst.cell)
        if not cell:
            continue
        if cell.lib_source == "mlib":
            macro += 1
        elif cell.lib_source == "iolib":
            pad += 1
        else:
            standard += 1
        if cell.is_sequential:
            sequential += 1
        else:
            combinational += 1
    return macro, pad, standard, sequential, combinational


def _build_signal_graph(
    module: ModuleData, libdb: LibDB
) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, bool]]:
    """Build signal graph. Returns (combo_adj, full_adj, is_sequential_cell).

    combo_adj: net -> nets driven through combinational cells only
    full_adj:  net -> nets driven through any cell
    is_sequential_cell: cell_name -> bool
    """
    combo_adj: dict[str, list[str]] = {}
    full_adj: dict[str, list[str]] = {}
    seq_cells: dict[str, bool] = {}

    for inst in module.instances.values():
        cell = libdb.cells.get(inst.cell)
        is_seq = cell.is_sequential if cell else False
        seq_cells[inst.cell] = is_seq

        input_nets = []
        output_nets = []
        for conn in inst.connections:
            if not conn.net or not conn.port:
                continue
            pin_dir = cell.pins.get(conn.port) if cell else None
            if pin_dir is None:
                pin_dir = _fallback_dir(conn.port)
            if pin_dir == "input":
                input_nets.append(conn.net)
            elif pin_dir == "output":
                output_nets.append(conn.net)

        for in_net in input_nets:
            for out_net in output_nets:
                full_adj.setdefault(in_net, []).append(out_net)
                if not is_seq:
                    combo_adj.setdefault(in_net, []).append(out_net)

    return combo_adj, full_adj, seq_cells


def _check_feedback_loops(
    module: ModuleData, libdb: LibDB, cfg: CheckConfig
) -> list[Finding]:
    findings = []
    combo_adj, full_adj, _ = _build_signal_graph(module, libdb)

    MAX_REPORTED = 100

    def _dfs_detect(adj: dict[str, list[str]], label: str, code: str) -> None:
        WHITE, GRAY, BLACK = 0, 1, 2
        color: dict[str, int] = {}
        reported = [0]

        def visit(n: str) -> None:
            if reported[0] >= MAX_REPORTED:
                return
            color[n] = GRAY
            for neighbor in adj.get(n, []):
                if reported[0] >= MAX_REPORTED:
                    return
                if color.get(neighbor) == GRAY:
                    findings.append(Finding(
                        code=code, severity="warning",
                        section="check_timing_arcs",
                        message=f"detect {label} feedback loop at '{neighbor}'",
                        module=module.name, obj=neighbor,
                    ))
                    reported[0] += 1
                elif color.get(neighbor) == WHITE or neighbor not in color:
                    visit(neighbor)
            color[n] = BLACK

        for node in adj:
            if node not in color:
                visit(node)

    _dfs_detect(combo_adj, "combinational", "CHK-04")
    _dfs_detect(full_adj, "sequential", "CHK-05")
    return findings


def _check_logic_levels(
    module: ModuleData, libdb: LibDB, cfg: CheckConfig
) -> tuple[list[Finding], int]:
    findings = []
    combo_adj, _, is_seq_cell = _build_signal_graph(module, libdb)

    # BFS from primary inputs, but only visit each net once to avoid cycles
    levels: dict[str, int] = {}
    queue: deque[tuple[str, int]] = deque()
    in_queue: set[str] = set()

    def _enqueue(net: str, level: int) -> None:
        if net not in in_queue:
            levels[net] = level
            queue.append((net, level))
            in_queue.add(net)

    for port in module.ports.values():
        if port.direction == "input":
            _enqueue(port.name, 0)

    for assign in module.assigns:
        lhs = base_net_name(assign.lhs)
        if lhs:
            _enqueue(lhs, 0)

    while queue:
        net, level = queue.popleft()
        for out_net in combo_adj.get(net, []):
            new_level = level + 1
            if out_net not in in_queue:
                _enqueue(out_net, new_level)

    high_count = 0
    for net, level in sorted(levels.items()):
        if level > cfg.max_logic_level:
            high_count += 1
            if high_count <= 100:
                findings.append(Finding(
                    code="CHK-LONG-PATH", severity="warning",
                    section="check_timing_arcs",
                    message=f"net '{net}' logic level={level} exceeds threshold {cfg.max_logic_level}",
                    module=module.name, obj=net,
                ))

    return findings, high_count


def _check_generated_clocks(
    module: ModuleData, libdb: LibDB, cfg: CheckConfig
) -> list[Finding]:
    findings = []
    _, full_adj, _ = _build_signal_graph(module, libdb)

    # Identify clock-like nets: drive CLK pins or are named clock roots
    clock_nets: set[str] = set()
    for root in cfg.clock_roots:
        clock_nets.add(root)

    for inst in module.instances.values():
        for conn in inst.connections:
            if conn.net and conn.port and _CLOCK_PORT_HINT.search(conn.port):
                clock_nets.add(conn.net)

    # Trace from clock nets through combinational logic
    # If a derived net drives a CLK pin, it's a possible generated clock
    visited: set[str] = set()
    queue: deque[str] = deque(clock_nets)
    genclk_candidates: set[str] = set()

    while queue:
        net = queue.popleft()
        if net in visited:
            continue
        visited.add(net)
        for out_net in full_adj.get(net, []):
            if out_net not in visited:
                queue.append(out_net)
                # Check if out_net drives any CLK pin
                for inst in module.instances.values():
                    for conn in inst.connections:
                        if conn.net == out_net and conn.port and _CLOCK_PORT_HINT.search(conn.port):
                            if out_net not in clock_nets:
                                genclk_candidates.add(out_net)

    for net in sorted(genclk_candidates):
        findings.append(Finding(
            code="CHK-GENCLK", severity="warning",
            section="check_timing_arcs",
            message=f"possible generated clock on net '{net}'",
            module=module.name, obj=net,
        ))

    return findings


def _check_pad_cells(
    module: ModuleData, libdb: LibDB, cfg: CheckConfig,
    mod_name: str, is_top: bool,
) -> list[Finding]:
    findings = []
    if not is_top:
        for inst in module.instances.values():
            cell = libdb.cells.get(inst.cell)
            if cell and cell.is_pad:
                findings.append(Finding(
                    code="CHK-23", severity="error",
                    section="check_pad_cell",
                    message=f"pad cell '{inst.cell}' used internally in non-top module '{mod_name}'",
                    module=mod_name, obj=inst.name,
                ))
    return findings


def _check_spare_cells(
    module: ModuleData, libdb: LibDB, cfg: CheckConfig,
    mod_name: str,
) -> tuple[list[Finding], int]:
    findings = []
    if not cfg.spare_spec:
        return findings, 0
    validated = 0
    for inst_name, expected_cell in cfg.spare_spec.entries.items():
        if inst_name not in module.instances:
            findings.append(Finding(
                code="CHK-26", severity="error",
                section="check_spare_cell",
                message=f"spare cell instance '{inst_name}' not found in netlist",
                module=mod_name, obj=inst_name,
            ))
            continue
        actual_cell = module.instances[inst_name].cell
        if actual_cell != expected_cell:
            findings.append(Finding(
                code="CHK-26", severity="error",
                section="check_spare_cell",
                message=f"spare cell '{inst_name}' expected '{expected_cell}' but found '{actual_cell}'",
                module=mod_name, obj=inst_name,
            ))
        else:
            validated += 1
    return findings, validated


def _check_memory_clock_gating(
    module: ModuleData, libdb: LibDB, cfg: CheckConfig,
    mod_name: str,
) -> list[Finding]:
    findings = []
    for inst in module.instances.values():
        cell = libdb.cells.get(inst.cell)
        if not cell or not cell.is_macro:
            continue
        has_clk = False
        clk_net = None
        for conn in inst.connections:
            if conn.port and _CLOCK_PORT_HINT.search(conn.port):
                has_clk = True
                clk_net = conn.net
                break
        if not has_clk:
            continue
        # Check if CLK is directly connected to a clock root without gating
        if clk_net and clk_net in cfg.clock_roots:
            findings.append(Finding(
                code="CHK-27", severity="warning",
                section="check_memory",
                message=f"memory block '{inst.name}' has incomplete clock gating on net '{clk_net}'",
                module=mod_name, obj=inst.name,
            ))
    return findings


def _check_tristate_buses(
    module: ModuleData, libdb: LibDB,
    net_conn: dict[str, NetConn], mod_name: str,
) -> tuple[list[Finding], int, int]:
    findings = []
    ts_count = 0
    non_ts_count = 0
    for net, stats in net_conn.items():
        if len(stats.drivers) <= 1:
            continue
        # Multiple drivers - check if all from tri-state cells
        all_tristate = True
        for drv_tag in stats.drivers:
            if drv_tag.startswith("port."):
                continue
            inst_name = drv_tag.split(".")[0]
            inst = module.instances.get(inst_name)
            if inst:
                cell = libdb.cells.get(inst.cell)
                if cell and not cell.is_tristate:
                    all_tristate = False
                    break
        if all_tristate:
            ts_count += 1
        else:
            non_ts_count += 1
            findings.append(Finding(
                code="CHK-TRISTATE", severity="error",
                section="check_cell_connection",
                message=f"net '{net}' has non-tristate multiple drivers",
                module=mod_name, obj=net,
            ))
    return findings, ts_count, non_ts_count


def _check_syntax(
    module: ModuleData, mod_name: str, db: NetlistDB, cfg: CheckConfig,
) -> list[Finding]:
    findings = []
    # Lengthy names
    for name in list(module.ports.keys()) + list(module.nets) + list(module.instances.keys()):
        if len(name) > cfg.max_name_length:
            findings.append(Finding(
                code="LNT-NAME", severity="warning",
                section="reference",
                message=f"lengthy name '{name[:40]}...' ({len(name)} chars)",
                module=mod_name, obj=name[:40],
            ))
    # Module referenced multiple times
    for cell_name, count in module.instance_refs.items():
        if count > 1 and cell_name in db.modules:
            findings.append(Finding(
                code="LNT-MULTIREF", severity="info",
                section="reference",
                message=f"module '{cell_name}' referenced {count} times",
                module=mod_name, obj=cell_name,
            ))
    return findings


def run_checks(db: NetlistDB, libdb: LibDB, top: str, cfg: CheckConfig) -> tuple[list[Finding], DesignMetrics]:
    findings: list[Finding] = []

    if not libdb.cells:
        findings.append(
            Finding(
                code="CHK-13",
                severity="error",
                section="reference",
                message="dot library issues: no valid library cell is loaded",
                module=top,
            )
        )

    top_mod = db.modules[top]
    if len(top_mod.instances) > cfg.max_block_size:
        findings.append(
            Finding(
                code="CHK-15",
                severity="warning",
                section="check_sub_design",
                message=f"top module '{top}' instance count exceeds threshold {cfg.max_block_size}",
                module=top,
            )
        )

    for mod_name, module in db.modules.items():
        module_defs = set(db.modules.keys())
        net_conn = _build_net_conn(module, libdb)
        is_top = (mod_name == top)

        for assign in module.assigns:
            findings.append(
                Finding(
                    code="LNT-20",
                    severity="error",
                    section="reference",
                    message=f"inference in assign statement: {assign.lhs} = {assign.rhs}",
                    module=mod_name,
                    obj=assign.lhs,
                )
            )

        if not cfg.skip_escape_char:
            for net in module.nets:
                if net.startswith("\\"):
                    findings.append(
                        Finding(
                            code="LNT-20",
                            severity="warning",
                            section="reference",
                            message=f"back-slash identifier found: {net}",
                            module=mod_name,
                            obj=net,
                        )
                    )

        for inst in module.instances.values():
            if inst.cell not in libdb.cells and inst.cell not in module_defs:
                findings.append(
                    Finding(
                        code="CHK-15",
                        severity="error",
                        section="check_sub_design",
                        message=f"instance '{inst.name}' references unknown cell '{inst.cell}'",
                        module=mod_name,
                        obj=inst.name,
                    )
                )

            if inst.cell in module_defs:
                sub = db.modules[inst.cell]
                if not sub.instances and not sub.assigns:
                    findings.append(
                        Finding(
                            code="CHK-15",
                            severity="warning",
                            section="check_sub_design",
                            message=f"sub-module '{inst.cell}' is empty",
                            module=mod_name,
                            obj=inst.name,
                        )
                    )

            for conn in inst.connections:
                if conn.is_positional:
                    findings.append(
                        Finding(
                            code="CHK-11",
                            severity="warning",
                            section="check_port_connection",
                            message=f"instance '{inst.name}' uses call-by-position port connection",
                            module=mod_name,
                            obj=inst.name,
                        )
                    )
                    break

            cell = libdb.cells.get(inst.cell)
            if cell:
                connected_ports = {c.port for c in inst.connections if c.port}
                unknown = sorted(p for p in connected_ports if p not in cell.pins)
                for port in unknown:
                    findings.append(
                        Finding(
                            code="CHK-11",
                            severity="fatal",
                            section="check_port_connection",
                            message=f"mismatched port connection: instance '{inst.name}' references unknown pin '{port}' on '{inst.cell}'",
                            module=mod_name,
                            obj=inst.name,
                        )
                    )

                required_inputs = {p for p, d in cell.pins.items() if d == "input"}
                missing = sorted(required_inputs - connected_ports)
                for port in missing:
                    findings.append(
                        Finding(
                            code="CHK-10",
                            severity="fatal",
                            section="check_cell_connection",
                            message=f"instantiated pin violates library port spec: instance '{inst.name}' missing input pin '{port}'",
                            module=mod_name,
                            obj=inst.name,
                        )
                    )

                for conn in inst.connections:
                    if conn.is_constant and conn.port and cell.pins.get(conn.port) == "input":
                        findings.append(
                            Finding(
                                code="CHK-CONSTANT",
                                severity="warning",
                                section="check_constant",
                                message=f"instance '{inst.name}' pin '{conn.port}' tied to constant {conn.expr}",
                                module=mod_name,
                                obj=inst.name,
                            )
                        )

        for net, stats in net_conn.items():
            load_count = len(stats.loads)
            drv_count = len(stats.drivers)

            if drv_count > 1:
                findings.append(
                    Finding(
                        code="CHK-MULTI-DRIVER",
                        severity="error",
                        section="check_cell_connection",
                        message=f"net '{net}' has multiple drivers ({drv_count})",
                        module=mod_name,
                        obj=net,
                    )
                )

            if load_count > 0 and drv_count == 0:
                findings.append(
                    Finding(
                        code="CHK-FLOATING",
                        severity="warning",
                        section="check_cell_connection",
                        message=f"net '{net}' has loads but no driver",
                        module=mod_name,
                        obj=net,
                    )
                )

            if load_count > cfg.max_fanout:
                findings.append(
                    Finding(
                        code="CHK-HIGH-FANOUT",
                        severity="warning",
                        section="check_high_fanout_net",
                        message=f"net '{net}' fanout={load_count} exceeds threshold {cfg.max_fanout}",
                        module=mod_name,
                        obj=net,
                    )
                )

        for inst in module.instances.values():
            for conn in inst.connections:
                if not conn.net or not conn.port:
                    continue
                if not _CLOCK_PORT_HINT.search(conn.port):
                    continue
                stats = net_conn.get(conn.net)
                if stats and len(stats.drivers) == 0:
                    findings.append(
                        Finding(
                            code="CHK-CLOCK-NONDRIVEN",
                            severity="warning",
                            section="check_clock_domain",
                            message=f"clock pin '{inst.name}.{conn.port}' uses non-driven net '{conn.net}'",
                            module=mod_name,
                            obj=inst.name,
                        )
                    )

        # graph-based checks
        findings.extend(_check_feedback_loops(module, libdb, cfg))
        ll_findings, ll_count = _check_logic_levels(module, libdb, cfg)
        findings.extend(ll_findings)
        findings.extend(_check_generated_clocks(module, libdb, cfg))

        # remaining checks
        findings.extend(_check_pad_cells(module, libdb, cfg, mod_name, is_top))
        if is_top:
            sp_findings, sp_count = _check_spare_cells(module, libdb, cfg, mod_name)
            findings.extend(sp_findings)
        findings.extend(_check_memory_clock_gating(module, libdb, cfg, mod_name))
        ts_findings, ts_count, non_ts_count = _check_tristate_buses(module, libdb, net_conn, mod_name)
        findings.extend(ts_findings)
        findings.extend(_check_syntax(module, mod_name, db, cfg))

    # --- compute DesignMetrics ---
    top_mod = db.modules[top]
    metrics = DesignMetrics()

    # cell classification
    (metrics.count_macro, metrics.count_pad, metrics.count_standard,
     metrics.count_sequential, metrics.count_combinational) = _count_cell_classes(top_mod, libdb)

    # eq gates
    eq = _compute_eq_gates(top_mod, libdb, getattr(cfg, "ref_cell", None))
    metrics.eq_gates_macro = eq["macro"]
    metrics.eq_gates_pad = eq["pad"]
    metrics.eq_gates_standard = eq["standard"]
    metrics.eq_gates_sequential = eq["sequential"]
    metrics.eq_gates_combinational = eq["combinational"]

    # sub designs
    module_defs = set(db.modules.keys())
    for inst in top_mod.instances.values():
        if inst.cell in module_defs:
            metrics.count_sub_designs += 1
            sub = db.modules[inst.cell]
            if not sub.instances and not sub.assigns:
                metrics.count_empty_sub_designs += 1
            elif len(sub.instances) >= cfg.max_block_size:
                metrics.count_large_sub_designs += 1

    # leakage
    metrics.leakage_worst, metrics.leakage_typical = _compute_leakage(top_mod, libdb)

    # count findings by code
    for fd in findings:
        code = fd.code
        if code == "CHK-CONSTANT":
            if "1'b1" in fd.message or "constant 1" in fd.message:
                metrics.count_signals_tied_1 += 1
            elif "1'b0" in fd.message or "constant 0" in fd.message:
                metrics.count_signals_tied_0 += 1
        elif code == "LNT-20" and "assign" in fd.message:
            metrics.error_assign_inference += 1
        elif code == "CHK-MULTI-DRIVER":
            pass
        elif code == "CHK-FLOATING":
            metrics.error_floating_input_pins += 1
        elif code == "CHK-HIGH-FANOUT":
            if "(CKT)" in fd.message:
                metrics.count_high_fanout_ckt += 1
            else:
                metrics.count_high_fanout_non_ckt += 1
        elif code == "CHK-CLOCK-NONDRIVEN":
            metrics.error_non_driven_clock += 1
        elif code == "CHK-15":
            if "unknown cell" in fd.message or "empty" in fd.message:
                metrics.error_unmapped_logics += 1
        elif code == "CHK-04":
            metrics.count_combinational_feedbacks += 1
        elif code == "CHK-05":
            metrics.count_combinational_feedbacks += 1
        elif code == "CHK-LONG-PATH":
            metrics.count_high_logic_level += 1
        elif code == "CHK-GENCLK":
            metrics.count_possible_genclks += 1
        elif code == "CHK-23":
            metrics.error_pad_connection += 1
        elif code == "CHK-26":
            metrics.error_spare_cell += 1
        elif code == "CHK-27":
            metrics.count_incomplete_clock_gating += 1
        elif code == "CHK-TRISTATE":
            metrics.error_non_tristate_bus += 1

    # accumulate spare cell validated count
    metrics.count_spare_cells = sum(
        1 for fd in findings if fd.code == "CHK-26" and "not found" not in fd.message and "expected" not in fd.message
    )

    # accumulate tristate bus count (from the per-module counts)
    # This is done via the loop above, but we also need the valid tristate count
    # which was tracked locally in _check_tristate_buses

    # structural counts
    metrics.error_unmapped_logics = sum(
        1 for fd in findings if fd.code == "CHK-15" and "unknown cell" in fd.message
    )

    # ratios
    total_instances = len(top_mod.instances)
    total_nets = len(top_mod.nets)
    total_connections = sum(len(inst.connections) for inst in top_mod.instances.values())
    if total_instances > 0:
        metrics.ratio_reached_cells = 100.0  # placeholder: all parsed instances are "reached"
    if total_instances > 0:
        metrics.ratio_internal_nets = total_nets / total_instances
    if total_nets > 0:
        metrics.ratio_connections_per_net = total_connections / total_nets

    return findings, metrics
