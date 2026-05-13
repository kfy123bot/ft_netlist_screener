from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import shlex
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.checker import CheckConfig, run_checks
from lib.lib_parser import parse_lib_files
from lib.netlist_db import SpareSpec
from lib.reporter import (
    write_analog_path_sdc,
    write_clock_tree_cell_rpt,
    write_spare_cell_sdc,
    write_uns_log,
    write_uns_report,
    write_validated_netlist,
)
from lib.utils import Logger
from lib.verilog_adapter import parse_verilog_files


def _parse_cmd_file(path: Path) -> list[str]:
    if not path.exists():
        raise FileNotFoundError(f"command file not found: {path}")

    tokens: list[str] = []
    block_opt: str | None = None
    block_values: list[str] = []

    for raw_line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.split("#", 1)[0].strip()
        if not line:
            continue

        if block_opt is not None:
            if "}" in line:
                before = line.split("}", 1)[0].strip()
                if before:
                    block_values.extend(shlex.split(before))
                for v in block_values:
                    tokens.extend([block_opt, v])
                block_opt = None
                block_values = []
            else:
                block_values.extend(shlex.split(line))
            continue

        if "{" in line:
            left, right = line.split("{", 1)
            opt = left.strip()
            if not opt.startswith("-"):
                continue
            block_opt = opt
            right = right.strip()
            if right:
                if "}" in right:
                    before = right.split("}", 1)[0].strip()
                    if before:
                        block_values.extend(shlex.split(before))
                    for v in block_values:
                        tokens.extend([block_opt, v])
                    block_opt = None
                    block_values = []
                else:
                    block_values.extend(shlex.split(right))
            continue

        parts = shlex.split(line)
        tokens.extend(parts)

    if block_opt is not None:
        raise ValueError(f"unterminated brace block for option: {block_opt}")

    return tokens


def _strip_file_args(argv: list[str]) -> list[str]:
    out: list[str] = []
    skip = False
    for i, tok in enumerate(argv):
        if skip:
            skip = False
            continue
        if tok in {"-file", "-f"}:
            if i + 1 < len(argv):
                skip = True
            continue
        out.append(tok)
    return out


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="ft_netlist_screen", description="UNS-like netlist screener")
    p.add_argument("-lib", action="append", default=[])
    p.add_argument("-iolib", action="append", default=[])
    p.add_argument("-mlib", action="append", default=[])
    p.add_argument("-netlist", action="append", default=[])
    p.add_argument("-ref")
    p.add_argument("-buf")
    p.add_argument("-top")
    p.add_argument("-file", "-f", dest="file")
    p.add_argument("-skip_escape_char", action="store_true")
    p.add_argument("-clock", action="append", default=[])
    p.add_argument("-max_block_size", type=int, default=300000)
    p.add_argument("-max_logic_level", type=int, default=50)
    p.add_argument("-max_fanout", type=int, default=100)
    p.add_argument("-analog_libpin", action="append", default=[])
    p.add_argument("-spare_spec")
    p.add_argument("-opath", default=".")
    p.add_argument("-verbose", action="store_true")
    return p


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = build_parser()

    probe = argparse.ArgumentParser(add_help=False)
    probe.add_argument("-file", "-f", dest="file")
    known, _ = probe.parse_known_args(argv)

    merged_argv = list(argv)
    if known.file:
        file_tokens = _parse_cmd_file(Path(known.file))
        merged_argv = file_tokens + _strip_file_args(argv)

    return parser.parse_args(merged_argv)


def _parse_spare_spec(path: str) -> SpareSpec:
    """Parse spare spec file. Format: 'inst_name (CellType)' per line."""
    entries: dict[str, str] = {}
    p = Path(path)
    if not p.exists():
        return SpareSpec(entries=entries)
    for raw_line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        # Format: "inst_name (CellType)" or "inst_name  CellType"
        if "(" in line:
            inst = line.split("(", 1)[0].strip()
            cell = line.split("(", 1)[1].rstrip(")").strip()
        else:
            parts = line.split()
            if len(parts) >= 2:
                inst, cell = parts[0], parts[1]
            else:
                continue
        if inst and cell:
            entries[inst] = cell
    return SpareSpec(entries=entries)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    logger = Logger()

    if not args.netlist:
        logger.fatal("-netlist is required")

    libdb = parse_lib_files(args.lib, args.iolib, args.mlib, logger)
    db = parse_verilog_files(args.netlist, logger)

    top = db.resolve_top(args.top)
    cfg = CheckConfig(
        max_fanout=args.max_fanout,
        max_block_size=args.max_block_size,
        max_logic_level=args.max_logic_level,
        skip_escape_char=args.skip_escape_char,
        ref_cell=args.ref,
        clock_roots=args.clock,
        analog_libpins=args.analog_libpin,
        spare_spec=_parse_spare_spec(args.spare_spec) if args.spare_spec else None,
    )

    findings, metrics = run_checks(db, libdb, top, cfg)

    output_dir = Path(args.opath).resolve()
    all_lib_files = [*args.lib, *args.iolib, *args.mlib]
    log_path = write_uns_log(
        output_dir,
        top,
        findings,
        all_lib_files,
        args.netlist,
        ref_cell=args.ref,
        max_fanout=args.max_fanout,
        max_logic_level=args.max_logic_level,
        libdb=libdb,
    )
    rpt_path = write_uns_report(output_dir, top, findings, db, metrics, libdb)

    validated_path = None
    if args.buf:
        validated_path = write_validated_netlist(output_dir, top, db.source_files, args.buf, logger)

    spare_sdc = None
    if args.spare_spec:
        spare_sdc = write_spare_cell_sdc(output_dir, args.spare_spec)

    analog_sdc = None
    if args.analog_libpin:
        analog_sdc = write_analog_path_sdc(output_dir, args.analog_libpin)

    clock_rpt = None
    if args.clock:
        clock_rpt = write_clock_tree_cell_rpt(output_dir, args.clock)

    sev_count = Counter(fd.severity.lower() for fd in findings)
    logger.info(f"generated: {log_path}")
    logger.info(f"generated: {rpt_path}")
    if validated_path:
        logger.info(f"generated: {validated_path}")
    if spare_sdc:
        logger.info(f"generated: {spare_sdc}")
    if analog_sdc:
        logger.info(f"generated: {analog_sdc}")
    if clock_rpt:
        logger.info(f"generated: {clock_rpt}")

    logger.info(
        f"finding summary: errors={sev_count.get('error', 0)}, warnings={sev_count.get('warning', 0)}"
    )

    if args.verbose:
        for fd in findings:
            print(f"{fd.severity.upper():7s} {fd.code:18s} {fd.module}: {fd.message}")

    if sev_count.get("error", 0) > 0:
        return 2
    if sev_count.get("warning", 0) > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
