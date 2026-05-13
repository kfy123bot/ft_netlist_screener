from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import re

from .netlist_db import DesignMetrics, Finding, LibDB, NetConn, NetlistDB
from .utils import Logger, now_stamp


def _build_net_conn_for_report(module, libdb: LibDB) -> dict[str, NetConn]:
    """Build net connectivity for profiling (simplified from checker)."""
    conns: dict[str, NetConn] = {}
    for port in module.ports.values():
        if port.name not in conns:
            conns[port.name] = NetConn()
        if port.direction == "input":
            conns[port.name].drivers.add(f"port.{port.name}")
        elif port.direction == "output":
            conns[port.name].loads.add(f"port.{port.name}")
    for inst in module.instances.values():
        for conn in inst.connections:
            if not conn.net:
                continue
            if conn.net not in conns:
                conns[conn.net] = NetConn()
            conns[conn.net].loads.add(f"{inst.name}.{conn.port or '?'}")
    return conns


SECTION_ORDER: list[tuple[str, str]] = [
    ("reference", "Analysis of Module Reference"),
    ("cell", "Analysis of Cell Reference"),
    ("port", "Analysis of Primary Port"),
    ("fanout_distribution", "Analysis of Fan-out Distribution"),
    ("hierarchy", "Analysis of Design Hierarchy"),
    ("check_memory", "Analysis of Memory (Incomplete Clock Gating on Memory Block)"),
    ("check_spare_cell", "Analysis Spare Cell (Enumeration of Spare Cell)"),
    ("check_sub_design", "Check Sub Block"),
    ("check_high_fanout_net", "Check High Fan-out Net"),
    ("check_timing_arcs", "Check Timing Arc"),
    ("check_cell_connection", "Check Cell Connectivity"),
    ("check_tristate", "Check Tri-state Bus"),
    ("check_port_connection", "Check Sub-module Port Connectivity"),
    ("check_pad_cell", "Check Pad Cell"),
    ("check_constant", "Check Constant Signal"),
    ("check_clock_domain", "Check Clock Domain"),
    ("check_analog_path", "Check Analog Path"),
    ("leakage_power", "Leakage Power"),
]


def _severity_rank(level: str) -> int:
    order = {"fatal": 3, "error": 2, "warning": 1, "info": 0}
    return order.get(level.lower(), 0)


def write_uns_log(
    output_dir: Path,
    top: str,
    findings: list[Finding],
    libs: list[str],
    netlists: list[str],
    *,
    ref_cell: str | None,
    max_fanout: int,
    max_logic_level: int,
    libdb: LibDB | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / f"{top}_uns.log"

    with out.open("w", encoding="utf-8") as f:
        f.write("Netlist screener v3.0b6 2006/01/11\n")
        f.write("Copyright (C) 2006, Global UniChip Corp.\n")
        f.write("All Rights Reserved.\n\n")

        f.write(f"({now_stamp()}) import design ...\n")
        for lib in libs:
            f.write(f"import library {lib} ...\n")
        for net in netlists:
            f.write(f"import {net} ...\n")

        f.write("initiate annotator ...\n")
        f.write("initiate case analysis ...\n")
        if ref_cell:
            ref_area = None
            if libdb and ref_cell in libdb.cells:
                ref_area = libdb.cells[ref_cell].area
            if ref_area is not None:
                f.write(f"info: apply '{ref_cell}(area:{ref_area})' as the base gate for computing equivalent gate count\n")
            else:
                f.write(f"info: apply '{ref_cell}' as the base gate for computing equivalent gate count\n")
        f.write(f"info: set high_fanout_threshold = {max_fanout}\n")
        f.write(f"info: set max_logic_level = {max_logic_level}\n")

        f.write(f"({now_stamp()}) check design rule ...\n")
        for finding in findings:
            level = finding.severity.lower()
            f.write(f"{level}: {finding.message} ({finding.code})\n")

        f.write(f"({now_stamp()}) summary ...\n")
        by_code: dict[tuple[str, str], int] = defaultdict(int)
        for finding in findings:
            by_code[(finding.code, finding.section)] += 1

        for (code, section), count in sorted(by_code.items()):
            sev = max(
                (fd.severity for fd in findings if fd.code == code),
                key=_severity_rank,
                default="warning",
            )
            f.write(
                f"{sev}: identify {count} issue(s), see '{section}' section on uns report ({code})\n"
            )

        sev_count = Counter(fd.severity.lower() for fd in findings)
        f.write(
            f"total {sev_count.get('error', 0)} error, {sev_count.get('warning', 0)} warning statements\n"
        )
        f.write("You should clarify those warning and error issues first before you use the UNS report!\n")

    return out


def _write_report_header(f, report_key: str, top: str) -> None:
    f.write("Profiling\n")
    f.write("***************************************************************************\n")
    f.write(f"Report : {report_key}\n")
    f.write("          -flatten\n")
    f.write(f"Design : {top}\n")
    f.write("Version: python-uns\n")
    f.write(f"Date   : {datetime.now().ctime()}\n")
    f.write("Comment:\n")
    f.write("    severity - fatal/error/warning/info\n")
    f.write("    code     - check code\n")
    f.write("    object   - object name\n")
    f.write("    message  - issue detail\n")
    f.write("***************************************************************************\n")


def _write_module_profiling(f, db: NetlistDB, top: str, libdb: LibDB) -> None:
    _write_report_header(f, "reference", top)
    f.write("Section: Analysis of Module Reference\n")
    f.write("module_name                  category     instances  area\n")
    f.write("---------------------------------------------------------------------------\n")
    top_mod = db.modules.get(top)
    if not top_mod:
        f.write("(no top module)\n")
    else:
        ref_counts = Counter()
        for inst in top_mod.instances.values():
            ref_counts[inst.cell] += 1
        for cell_name, count in ref_counts.most_common():
            cell = libdb.cells.get(cell_name)
            if cell:
                cat = cell.lib_source or "standard"
                area = f"{cell.area:.2f}" if cell.area else "-"
            elif cell_name in db.modules:
                cat = "sub-design"
                area = "-"
            else:
                cat = "unknown"
                area = "-"
            f.write(f"{cell_name:<28s} {cat:<12s} {count:<10d} {area}\n")
    f.write("---------------------------------------------------------------------------\n\n")


def _write_cell_profiling(f, db: NetlistDB, top: str, libdb: LibDB) -> None:
    _write_report_header(f, "cell", top)
    f.write("Section: Analysis of Cell Reference\n")
    f.write("cell_name                    type          area     instances\n")
    f.write("---------------------------------------------------------------------------\n")
    top_mod = db.modules.get(top)
    if top_mod:
        ref_counts = Counter()
        for inst in top_mod.instances.values():
            ref_counts[inst.cell] += 1
        for cell_name, count in ref_counts.most_common():
            cell = libdb.cells.get(cell_name)
            if cell:
                ctype = "seq" if cell.is_sequential else "combo"
                if cell.is_pad:
                    ctype = "pad"
                elif cell.is_macro:
                    ctype = "macro"
                area = f"{cell.area:.2f}" if cell.area else "-"
            else:
                ctype = "unknown"
                area = "-"
            f.write(f"{cell_name:<28s} {ctype:<12s} {area:<9s} {count}\n")
    f.write("---------------------------------------------------------------------------\n\n")


def _write_port_profiling(f, top_mod, db: NetlistDB, libdb: LibDB) -> None:
    _write_report_header(f, "port", top_mod.name)
    f.write("Section: Analysis of Primary Port\n")
    f.write("port                         dir   num attr  conn\n")
    f.write("---------------------------------------------------------------------------\n")
    for port_name, port in sorted(top_mod.ports.items()):
        # Count connections
        conn_count = 0
        for inst in top_mod.instances.values():
            for conn in inst.connections:
                if conn.net == port_name:
                    conn_count += 1
        # Determine attributes
        attr = ""
        if port.direction == "input":
            has_driver = any(
                inst for inst in top_mod.instances.values()
                for conn in inst.connections
                if conn.net == port_name and conn.port
            )
            if not has_driver:
                attr += "f"
        conn_str = f"{conn_count}" if conn_count > 0 else "(floating)"
        f.write(f"{port_name:<28s} {port.direction:<5s} {conn_count:<4d} {attr:<5s} {conn_str}\n")
    f.write("---------------------------------------------------------------------------\n\n")


def _write_fanout_distribution(f, top_mod, net_conn: dict) -> None:
    _write_report_header(f, "fanout_distribution", top_mod.name)
    f.write("Section: Analysis of Fan-out Distribution\n")
    buckets = {"1": 0, "2-5": 0, "6-10": 0, "11-50": 0, "51-100": 0, "100+": 0}
    for net, stats in net_conn.items():
        fo = len(stats.loads)
        if fo <= 0:
            continue
        elif fo == 1:
            buckets["1"] += 1
        elif fo <= 5:
            buckets["2-5"] += 1
        elif fo <= 10:
            buckets["6-10"] += 1
        elif fo <= 50:
            buckets["11-50"] += 1
        elif fo <= 100:
            buckets["51-100"] += 1
        else:
            buckets["100+"] += 1
    f.write("fanout_range   count\n")
    f.write("---------------------------------------------------------------------------\n")
    for bucket, count in buckets.items():
        f.write(f"{bucket:<14s} {count}\n")
    f.write("---------------------------------------------------------------------------\n\n")


def _write_hierarchy_profiling(f, db: NetlistDB, libdb: LibDB, top: str) -> None:
    _write_report_header(f, "hierarchy", top)
    f.write("Section: Analysis of Design Hierarchy\n")
    f.write("module_name                  depth  instances  eq_gates   ff_count\n")
    f.write("---------------------------------------------------------------------------\n")

    def _count_module(mod_name: str, depth: int) -> tuple[int, float, int]:
        mod = db.modules.get(mod_name)
        if not mod:
            return 0, 0.0, 0
        inst_count = len(mod.instances)
        eq_gates = 0.0
        ff_count = 0
        for inst in mod.instances.values():
            cell = libdb.cells.get(inst.cell)
            if cell:
                if cell.area:
                    eq_gates += cell.area
                if cell.is_sequential:
                    ff_count += 1
            if inst.cell in db.modules:
                si, sg, sf = _count_module(inst.cell, depth + 1)
                inst_count += si
                eq_gates += sg
                ff_count += sf
        return inst_count, eq_gates, ff_count

    top_mod = db.modules.get(top)
    if top_mod:
        f.write(f"{top:<28s} {0:<6d} {len(top_mod.instances):<10d} {'-':<9s} {'-'}\n")
        for inst in top_mod.instances.values():
            if inst.cell in db.modules:
                ic, eg, fc = _count_module(inst.cell, 1)
                f.write(f"  {inst.cell:<26s} {1:<6d} {ic:<10d} {eg:<9.2f} {fc}\n")
    f.write("---------------------------------------------------------------------------\n\n")


def write_uns_report(
    output_dir: Path, top: str, findings: list[Finding],
    db: NetlistDB, metrics: DesignMetrics, libdb: LibDB | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / f"{top}_uns.rpt"

    grouped: dict[str, list[Finding]] = defaultdict(list)
    for fd in findings:
        grouped[fd.section].append(fd)

    all_sections = [key for key, _ in SECTION_ORDER]
    all_sections.extend(sec for sec in grouped.keys() if sec not in all_sections)

    with out.open("w", encoding="utf-8") as f:
        f.write("UNS Report\n")
        f.write(f"Design : {top}\n")
        f.write(f"Date   : {datetime.now().ctime()}\n\n")

        f.write("Design Content\n")
        f.write("Engineering Rule Check\n")
        f.write("Report Summary\n\n")

        # Profiling sections (Design Content)
        top_mod = db.modules.get(top)
        if top_mod and libdb:
            _write_module_profiling(f, db, top, libdb)
            _write_cell_profiling(f, db, top, libdb)
            _write_port_profiling(f, top_mod, db, libdb)
            net_conn_top = _build_net_conn_for_report(top_mod, libdb)
            _write_fanout_distribution(f, top_mod, net_conn_top)
            _write_hierarchy_profiling(f, db, libdb, top)

        # Engineering Rule Check sections
        title_map = dict(SECTION_ORDER)
        check_sections = [s for s in all_sections if s.startswith("check_")]
        for section in check_sections:
            title = title_map.get(section, section)
            rows = grouped.get(section, [])

            _write_report_header(f, section, top)
            f.write(f"Section: {title}\n")
            f.write("severity  code               object                     message\n")
            f.write("---------------------------------------------------------------------------\n")

            if not rows:
                f.write("(none)\n")
            else:
                for fd in rows:
                    obj = fd.obj or "-"
                    f.write(f"{fd.severity:<8s}  {fd.code:<17s}  {obj:<25.25s}  {fd.message}\n")

            f.write("---------------------------------------------------------------------------\n")
            f.write(f"total {len(rows)} records\n\n")

        sev_count = Counter(fd.severity.lower() for fd in findings)
        top_mod = db.modules[top]
        total_instances = len(top_mod.instances)
        total_nets = len(top_mod.nets)
        total_ports = len(top_mod.ports)
        assign_count = len(top_mod.assigns)

        by_section = Counter(fd.section for fd in findings)

        f.write("Design Summary\n")
        f.write("Description                          Value           Section\n")
        f.write("----------------------------------------------------------------------\n")

        # eq gates
        f.write(f"eq. gates of macro cells:            {metrics.eq_gates_macro:<14.2f} [reference,cell]\n")
        f.write(f"eq. gates of pad cells:              {metrics.eq_gates_pad:<14.2f} [reference]\n")
        f.write(f"eq. gates of standard cells:         {metrics.eq_gates_standard:<14.2f} [reference]\n")
        f.write(f"eq. gates of sequential cells:       {metrics.eq_gates_sequential:<14.2f} [reference]\n")
        f.write(f"eq. gates of combinational cells:    {metrics.eq_gates_combinational:<14.2f} [reference]\n")

        # cell counts
        f.write(f"number of macro cells:               {metrics.count_macro:<14d} [reference,cell]\n")
        f.write(f"number of pad cells:                 {metrics.count_pad:<14d} [reference]\n")
        f.write(f"number of standard cells:            {metrics.count_standard:<14d} [reference]\n")
        f.write(f"number of sequential cells:          {metrics.count_sequential:<14d} [reference]\n")
        f.write(f"number of combinational cells:       {metrics.count_combinational:<14d} [reference]\n")

        # structural
        f.write(f"number of instances:                 {total_instances:<14d} [reference,cell]\n")
        f.write(f"number of bufs for assign statement: {assign_count:<14d} [reference]\n")
        f.write(f"number of sub designs:               {metrics.count_sub_designs:<14d} [hierarchy,check_sub_design]\n")
        f.write(f"number of large sub designs:         {metrics.count_large_sub_designs:<14d} [hierarchy,check_sub_design]\n")
        f.write(f"number of empty sub designs:         {metrics.count_empty_sub_designs:<14d} [hierarchy,check_sub_design]\n")
        f.write(f"number of internal nets:             {total_nets:<14d} [fanout_distribution]\n")
        f.write(f"number of flattened primary ports:   {total_ports:<14d} [port,check_port_connection]\n")
        f.write(f"number of signals tied to 1'b1:      {metrics.count_signals_tied_1:<14d} [check_constant]\n")
        f.write(f"number of signals tied to 1'b0:      {metrics.count_signals_tied_0:<14d} [check_constant]\n")
        f.write(f"number of combinational feedbacks:   {metrics.count_combinational_feedbacks:<14d} [check_timing_arcs]\n")
        f.write(f"number of high fanout exclude CKT:   {metrics.count_high_fanout_non_ckt:<14d} [check_high_fanout_net]\n")
        f.write(f"number of high fanout on CKT:        {metrics.count_high_fanout_ckt:<14d} [check_high_fanout_net]\n")
        f.write(f"number of high logic level:          {metrics.count_high_logic_level:<14d} [check_timing_arcs]\n")
        f.write(f"number of possible generated clocks: {metrics.count_possible_genclks:<14d} [check_timing_arcs]\n")
        f.write(f"number of clock tree cells:          {metrics.count_clock_tree_cells:<14d} [check_clock_domain]\n")
        f.write(f"number of spare cells:               {metrics.count_spare_cells:<14d} [check_spare_cell]\n")
        f.write(f"number of tri-state buses:           {metrics.count_tristate_buses:<14d} [check_cell_connection]\n")
        f.write(f"number of incomplete clock gating:   {metrics.count_incomplete_clock_gating:<14d} [check_memory]\n")

        # errors
        f.write(f"error floating input pins:           {metrics.error_floating_input_pins:<14d} [check_cell_connection]\n")
        f.write(f"error unmapped logics:               {metrics.error_unmapped_logics:<14d} [check_sub_design]\n")
        f.write(f"error inference in assign statement: {metrics.error_assign_inference:<14d} [reference]\n")
        f.write(f"error non-driven clock pins:         {metrics.error_non_driven_clock:<14d} [check_clock_domain]\n")

        # ratios
        f.write(f"ratio of reached_cells/leaf_cells:   {metrics.ratio_reached_cells:<13.2f}% [check_timing_arcs,check_cell_connection]\n")
        f.write(f"ratio of internal_nets/leaf_cells:   {metrics.ratio_internal_nets:<14.2f} [fanout_distribution,check_cell_connection]\n")
        f.write(f"ratio of connections/internal_nets:  {metrics.ratio_connections_per_net:<14.2f} [fanout_distribution]\n")

        # leakage
        f.write(f"leakage power consumption:     {metrics.leakage_worst:.2f}(nW)/{metrics.leakage_typical:.2f}(nW) [leakage_power]\n")

        # totals
        f.write(f"total errors:                        {sev_count.get('error', 0):<14d} [summary]\n")
        f.write(f"total warnings:                      {sev_count.get('warning', 0):<14d} [summary]\n")
        f.write("----------------------------------------------------------------------\n")

    return out


_ASSIGN_RE = re.compile(r"^\s*assign\s+(?P<lhs>[^=;]+?)\s*=\s*(?P<rhs>[^;]+?)\s*;\s*$")


def write_validated_netlist(
    output_dir: Path,
    top: str,
    source_files: list[str],
    buffer_cell: str,
    logger: Logger,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / f"{top}_validated.v"

    buf_idx = 0
    out_lines: list[str] = []
    for src in source_files:
        path = Path(src)
        out_lines.append(f"// source: {path}")
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = _ASSIGN_RE.match(line)
            if not m:
                out_lines.append(line)
                continue
            lhs = m.group("lhs").strip()
            rhs = m.group("rhs").strip()
            buf_idx += 1
            out_lines.append(
                f"{buffer_cell} UNS_BUF_{buf_idx} ( .I({rhs}), .Z({lhs}) );"
            )
        out_lines.append("")

    out.write_text("\n".join(out_lines), encoding="utf-8")
    logger.info(f"validated netlist generated with {buf_idx} assign replacements")
    return out


def write_spare_cell_sdc(output_dir: Path, spare_spec_file: str) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "spare_cell.sdc"

    lines: list[str] = ["# Auto-generated by ft_netlist_screen", "# from -spare_spec", ""]
    spec = Path(spare_spec_file)
    if spec.exists():
        for raw in spec.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            inst = line.split("(", 1)[0].strip()
            if inst:
                lines.append(f"set_dont_touch [get_cells {inst}]")
    else:
        lines.append(f"# warning: spare spec not found: {spare_spec_file}")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def write_analog_path_sdc(output_dir: Path, analog_libpins: list[str]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "analog_path.sdc"

    lines = ["# Auto-generated by ft_netlist_screen", "# from -analog_libpin", ""]
    if not analog_libpins:
        lines.append("# no analog libpin specified")
    else:
        for pin in analog_libpins:
            lines.append(f"# analog_libpin: {pin}")
        lines.append("# TODO: add project-specific dont-touch constraints for analog paths")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


def write_clock_tree_cell_rpt(output_dir: Path, clock_roots: list[str]) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    out = output_dir / "clock_tree_cell.rpt"

    lines = ["Clock Tree Cell Report", "======================", ""]
    if not clock_roots:
        lines.append("No clock roots specified.")
    else:
        lines.append("Clock roots:")
        for root in clock_roots:
            lines.append(f"- {root}")
        lines.append("")
        lines.append("# TODO: populate detailed clock tree cell profiling")

    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
