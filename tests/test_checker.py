from pathlib import Path

from lib.checker import CheckConfig, run_checks
from lib.lib_parser import parse_lib_files
from lib.utils import Logger
from lib.verilog_adapter import parse_verilog_files


def test_checker_emits_expected_core_findings():
    logger = Logger()
    db = parse_verilog_files([str(Path("tests/fixtures/minimal.v"))], logger)
    libdb = parse_lib_files([str(Path("tests/fixtures/cells.lib"))], logger)

    findings = run_checks(db, libdb, "top", CheckConfig(max_fanout=2))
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
