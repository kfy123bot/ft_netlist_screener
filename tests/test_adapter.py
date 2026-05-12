from pathlib import Path

from lib.utils import Logger
from lib.verilog_adapter import parse_verilog_files


def test_parse_fixture_netlist():
    fixture = Path("tests/fixtures/minimal.v")
    db = parse_verilog_files([str(fixture)], Logger())

    assert "top" in db.modules
    assert "child" in db.modules
    top = db.modules["top"]

    assert "u1" in top.instances
    assert top.instances["u1"].cell == "NAND2X1"
    assert len(top.assigns) == 1
    assert "a" in top.ports
    assert top.ports["a"].direction == "input"
