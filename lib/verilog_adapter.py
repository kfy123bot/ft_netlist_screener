from __future__ import annotations

from pathlib import Path
import re

from pyverilog.ast_code_generator.codegen import ASTCodeGenerator
from pyverilog.vparser.ast import (
    Assign,
    Decl,
    Identifier,
    Inout,
    Input,
    InstanceList,
    IntConst,
    Ioport,
    ModuleDef,
    Output,
    Partselect,
    Pointer,
    Reg,
    Tri,
    Wire,
)
from pyverilog.vparser.parser import VerilogParser

from .netlist_db import AssignStmt, Connection, Instance, NetlistDB, PortDecl
from .utils import Logger, base_net_name, is_constant_expr


def _width_of(node) -> int:
    width = getattr(node, "width", None)
    if width is None:
        return 1

    msb = getattr(width, "msb", None)
    lsb = getattr(width, "lsb", None)
    if isinstance(msb, IntConst) and isinstance(lsb, IntConst):
        try:
            return abs(int(msb.value, 0) - int(lsb.value, 0)) + 1
        except ValueError:
            return 1
    return 1


def _expr_to_text(node, codegen: ASTCodeGenerator) -> str:
    if node is None:
        return ""
    if isinstance(node, Identifier):
        return node.name
    if isinstance(node, Pointer):
        base = _expr_to_text(node.var, codegen)
        idx = _expr_to_text(node.ptr, codegen)
        return f"{base}[{idx}]"
    if isinstance(node, Partselect):
        base = _expr_to_text(node.var, codegen)
        msb = _expr_to_text(node.msb, codegen)
        lsb = _expr_to_text(node.lsb, codegen)
        return f"{base}[{msb}:{lsb}]"
    return codegen.visit(node)


_NET_TOKEN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_$]*|\\[^\s]+)")


def _extract_net(expr: str) -> str | None:
    base = base_net_name(expr)
    if base:
        return base
    m = _NET_TOKEN_RE.match(expr.strip())
    if m:
        return m.group(1)
    return None


def _record_port_decl(module, decl_node) -> None:
    direction = decl_node.__class__.__name__.lower()
    width = _width_of(decl_node)
    module.ports[decl_node.name] = PortDecl(
        name=decl_node.name,
        direction=direction,
        width=width,
    )
    module.nets.add(decl_node.name)
    if width > 1:
        module.bus_decls[decl_node.name] = width


def parse_verilog_files(paths: list[str], logger: Logger) -> NetlistDB:
    db = NetlistDB()
    parser = VerilogParser(debug=False)
    codegen = ASTCodeGenerator()

    for p in paths:
        path = Path(p)
        if not path.exists():
            logger.warn(f"netlist file not found: {p}")
            continue

        logger.section(f"netlist: {path}")
        text = path.read_text(encoding="utf-8", errors="ignore")
        ast = parser.parse(text)
        db.source_files.append(str(path))

        for definition in ast.description.definitions:
            if not isinstance(definition, ModuleDef):
                continue

            mod = db.ensure_module(definition.name)

            if definition.portlist is not None:
                for port in definition.portlist.ports:
                    if isinstance(port, Ioport) and port.first is not None:
                        first = port.first
                        if isinstance(first, (Input, Output, Inout)):
                            _record_port_decl(mod, first)

            for item in definition.items:
                if isinstance(item, Decl):
                    for decl in item.list:
                        if isinstance(decl, (Input, Output, Inout)):
                            _record_port_decl(mod, decl)
                        elif isinstance(decl, (Wire, Tri, Reg)):
                            mod.nets.add(decl.name)
                            w = _width_of(decl)
                            if w > 1:
                                mod.bus_decls[decl.name] = w

                elif isinstance(item, InstanceList):
                    for inst_node in item.instances:
                        inst_name = inst_node.name or f"{item.module}__anon"
                        inst = Instance(name=inst_name, cell=item.module)

                        for arg in inst_node.portlist or []:
                            expr = _expr_to_text(arg.argname, codegen).strip()
                            net = _extract_net(expr) if expr and not is_constant_expr(expr) else None
                            conn = Connection(
                                port=arg.portname or "",
                                expr=expr,
                                net=net,
                                is_constant=is_constant_expr(expr),
                                is_positional=arg.portname is None,
                            )
                            inst.connections.append(conn)
                            if net:
                                mod.nets.add(net)

                        mod.instances[inst_name] = inst
                        mod.instance_refs[item.module] += 1

                elif isinstance(item, Assign):
                    lhs = _expr_to_text(item.left, codegen).strip()
                    rhs = _expr_to_text(item.right, codegen).strip()
                    mod.assigns.append(AssignStmt(lhs=lhs, rhs=rhs))
                    left_net = _extract_net(lhs)
                    right_net = _extract_net(rhs)
                    if left_net:
                        mod.nets.add(left_net)
                    if right_net and not is_constant_expr(rhs):
                        mod.nets.add(right_net)

    logger.info(f"parsed {len(db.modules)} modules from {len(db.source_files)} netlist files")
    return db
