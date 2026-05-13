from pathlib import Path

from lib.checker import CheckConfig, run_checks
from lib.lib_parser import parse_lib_files
from lib.netlist_db import SpareSpec
from lib.utils import Logger
from lib.verilog_adapter import parse_verilog_files

FIXTURE_LIB = str(Path("tests/fixtures/cells.lib"))
FIXTURE_V = str(Path("tests/fixtures/minimal.v"))


def test_checker_emits_expected_core_findings():
    logger = Logger()
    db = parse_verilog_files([str(Path("tests/fixtures/minimal.v"))], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)

    findings, metrics = run_checks(db, libdb, "top", CheckConfig(max_fanout=2))
    codes = {fd.code for fd in findings}

    assert "LNT-20" in codes
    assert "CHK-15" in codes
    assert "CHK-MULTI-DRIVER" in codes

    assign_findings = [fd for fd in findings if fd.code == "LNT-20"]
    assert assign_findings
    assert all(fd.section == "reference" for fd in assign_findings)

    unmapped_findings = [fd for fd in findings if fd.code == "CHK-15"]
    assert unmapped_findings
    assert any(fd.section == "check_sub_design" for fd in unmapped_findings)


def test_feedback_loop_detection():
    logger = Logger()
    db = parse_verilog_files([str(Path("tests/fixtures/feedback.v"))], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    findings, _ = run_checks(db, libdb, "top", CheckConfig())
    codes = {fd.code for fd in findings}
    assert "CHK-04" in codes


def test_logic_level_exceeds_threshold():
    logger = Logger()
    db = parse_verilog_files([str(Path("tests/fixtures/minimal.v"))], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    findings, metrics = run_checks(db, libdb, "top", CheckConfig(max_logic_level=0))
    codes = {fd.code for fd in findings}
    assert "CHK-LONG-PATH" in codes
    assert metrics.count_high_logic_level > 0


def test_generated_clock_detection():
    logger = Logger()
    db = parse_verilog_files([str(Path("tests/fixtures/minimal.v"))], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    findings, metrics = run_checks(
        db, libdb, "top", CheckConfig(clock_roots=["clk"])
    )
    # minimal.v: clk drives DFFPOSX1 CLK pin, no generated clocks expected
    # but the check should run without error
    assert isinstance(findings, list)


def test_design_metrics_populated():
    logger = Logger()
    db = parse_verilog_files([str(Path("tests/fixtures/minimal.v"))], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    _, metrics = run_checks(db, libdb, "top", CheckConfig(max_fanout=2, ref_cell="NAND2X1"))
    assert metrics.count_standard > 0
    assert metrics.count_sequential > 0
    assert metrics.count_combinational > 0
    assert metrics.eq_gates_standard > 0
    assert metrics.ratio_reached_cells == 100.0


def test_spare_cell_valid():
    logger = Logger()
    db = parse_verilog_files([FIXTURE_V], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    spare = SpareSpec(entries={"u1": "NAND2X1", "u3": "INVX1"})
    findings, metrics = run_checks(db, libdb, "top", CheckConfig(spare_spec=spare))
    codes = {fd.code for fd in findings}
    assert "CHK-26" not in codes
    assert metrics.error_spare_cell == 0


def test_spare_cell_missing():
    logger = Logger()
    db = parse_verilog_files([FIXTURE_V], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    spare = SpareSpec(entries={"nonexistent": "INVX1"})
    findings, _ = run_checks(db, libdb, "top", CheckConfig(spare_spec=spare))
    codes = {fd.code for fd in findings}
    assert "CHK-26" in codes


def test_syntax_multi_ref():
    logger = Logger()
    db = parse_verilog_files([FIXTURE_V], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    findings, _ = run_checks(db, libdb, "top", CheckConfig())
    # minimal.v has child u4 - only one instance, so no LNT-MULTIREF
    codes = {fd.code for fd in findings}
    assert "LNT-MULTIREF" not in codes


def test_tristate_check_runs():
    logger = Logger()
    db = parse_verilog_files([FIXTURE_V], logger)
    libdb = parse_lib_files([FIXTURE_LIB], [], [], logger)
    findings, metrics = run_checks(db, libdb, "top", CheckConfig())
    # minimal.v has no tristate cells
    assert metrics.count_tristate_buses == 0
