from __future__ import annotations

from collections import Counter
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
    bus_decls: dict[str, int] = field(default_factory=dict)
    instance_refs: Counter = field(default_factory=Counter)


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
    lib_source: str = ""
    is_pad: bool = False
    is_macro: bool = False


@dataclass
class LibDB:
    cells: dict[str, LibCell] = field(default_factory=dict)
    source_map: dict[str, str] = field(default_factory=dict)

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


@dataclass
class DesignMetrics:
    eq_gates_macro: float = 0.0
    eq_gates_pad: float = 0.0
    eq_gates_standard: float = 0.0
    eq_gates_sequential: float = 0.0
    eq_gates_combinational: float = 0.0
    count_macro: int = 0
    count_pad: int = 0
    count_standard: int = 0
    count_sequential: int = 0
    count_combinational: int = 0
    count_sub_designs: int = 0
    count_large_sub_designs: int = 0
    count_empty_sub_designs: int = 0
    count_tie_hi: int = 0
    count_tie_lo: int = 0
    count_signals_tied_1: int = 0
    count_signals_tied_0: int = 0
    count_combinational_feedbacks: int = 0
    count_high_fanout_non_ckt: int = 0
    count_high_fanout_ckt: int = 0
    count_high_logic_level: int = 0
    count_possible_genclks: int = 0
    count_clock_tree_cells: int = 0
    count_spare_cells: int = 0
    count_tristate_buses: int = 0
    count_incomplete_clock_gating: int = 0
    error_floating_input_pins: int = 0
    error_floating_inout_pins: int = 0
    error_output_tie_constant: int = 0
    error_unmapped_logics: int = 0
    error_assign_inference: int = 0
    error_non_tristate_bus: int = 0
    error_tristate_bus: int = 0
    error_port_connection: int = 0
    error_pad_connection: int = 0
    error_spare_cell: int = 0
    error_non_driven_clock: int = 0
    error_digital_analog: int = 0
    ratio_reached_cells: float = 0.0
    ratio_internal_nets: float = 0.0
    ratio_connections_per_net: float = 0.0
    leakage_worst: float = 0.0
    leakage_typical: float = 0.0


@dataclass
class SpareSpec:
    entries: dict[str, str] = field(default_factory=dict)
