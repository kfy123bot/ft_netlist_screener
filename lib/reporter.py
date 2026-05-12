from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
import re

from .netlist_db import Finding, NetlistDB
from .utils import Logger, now_stamp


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


def write_uns_report(output_dir: Path, top: str, findings: list[Finding], db: NetlistDB) -> Path:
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

        title_map = dict(SECTION_ORDER)
        for section in all_sections:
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
        f.write(f"number of instances:                 {total_instances:<14d} [reference,cell]\n")
        f.write(f"number of internal nets:             {total_nets:<14d} [fanout_distribution]\n")
        f.write(f"number of flattened primary ports:   {total_ports:<14d} [port,check_port_connection]\n")
        f.write(f"number of bufs for assign statement: {assign_count:<14d} [reference]\n")
        f.write(
            f"error unmapped logics:               {by_section.get('check_sub_design', 0):<14d} [check_sub_design]\n"
        )
        f.write(
            f"error floating/multi-driver:         {by_section.get('check_cell_connection', 0):<14d} [check_cell_connection]\n"
        )
        f.write(
            f"error non-driven clock pins:         {by_section.get('check_clock_domain', 0):<14d} [check_clock_domain]\n"
        )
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
