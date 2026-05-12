from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class PortDecl:
    name: str
    direction: str
    width: int = 1


@dataclass
class Connection:
    port: str
    expr: str
    net: str | None
    is_constant: bool
    is_positional: bool = False


@dataclass
class Instance:
    name: str
    cell: str
    connections: list[Connection] = field(default_factory=list)


@dataclass
class AssignStmt:
    lhs: str
    rhs: str


@dataclass
class ModuleData:
    name: str
    ports: dict[str, PortDecl] = field(default_factory=dict)
    nets: set[str] = field(default_factory=set)
    instances: dict[str, Instance] = field(default_factory=dict)
    assigns: list[AssignStmt] = field(default_factory=list)


@dataclass
class NetConn:
    drivers: set[str] = field(default_factory=set)
    loads: set[str] = field(default_factory=set)


@dataclass
class NetlistDB:
    modules: dict[str, ModuleData] = field(default_factory=dict)
    source_files: list[str] = field(default_factory=list)

    def ensure_module(self, name: str) -> ModuleData:
        if name not in self.modules:
            self.modules[name] = ModuleData(name=name)
        return self.modules[name]

    def resolve_top(self, top: str | None) -> str:
        if top:
            if top not in self.modules:
                raise ValueError(f"top module not found: {top}")
            return top
        if not self.modules:
            raise ValueError("no modules parsed from netlist")
        return next(iter(self.modules.keys()))


@dataclass
class LibCell:
    name: str
    pins: dict[str, str] = field(default_factory=dict)
    area: float | None = None
    leakage: float | None = None
    is_sequential: bool = False
    is_tristate: bool = False


@dataclass
class LibDB:
    cells: dict[str, LibCell] = field(default_factory=dict)

    def has_cell(self, name: str) -> bool:
        return name in self.cells


@dataclass
class Finding:
    code: str
    severity: str
    section: str
    message: str
    module: str
    obj: str | None = None
