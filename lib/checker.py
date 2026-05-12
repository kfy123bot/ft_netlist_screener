from __future__ import annotations

from dataclasses import dataclass
import re

from .netlist_db import Finding, LibDB, ModuleData, NetConn, NetlistDB
from .utils import base_net_name


_OUTPUT_PORT_HINT = re.compile(r"^(Y|Z|Q|QN|O|OUT)", re.IGNORECASE)
_CLOCK_PORT_HINT = re.compile(r"(CLK|CK|CLOCK)", re.IGNORECASE)


@dataclass
class CheckConfig:
    max_fanout: int = 100
    max_block_size: int = 300000
    max_logic_level: int = 50
    skip_escape_char: bool = False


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


def run_checks(db: NetlistDB, libdb: LibDB, top: str, cfg: CheckConfig) -> list[Finding]:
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

    return findings
