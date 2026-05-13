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


def test_bus_decls_populated(tmp_path):
    v = tmp_path / "bus.v"
    v.write_text(
        "module busmod(input [7:0] data, output [3:0] out);\n"
        "  wire [15:0] internal;\n"
        "endmodule\n"
    )
    db = parse_verilog_files([str(v)], Logger())
    mod = db.modules["busmod"]
    assert mod.bus_decls["data"] == 8
    assert mod.bus_decls["out"] == 4
    assert mod.bus_decls["internal"] == 16


def test_instance_ref_count():
    fixture = Path("tests/fixtures/minimal.v")
    db = parse_verilog_files([str(fixture)], Logger())
    top = db.modules["top"]
    # minimal.v: NAND2X1 u1, DFFPOSX1 u2, INVX1 u3, child u4, UNKX1 u5
    assert top.instance_refs["NAND2X1"] == 1
    assert top.instance_refs["child"] == 1
