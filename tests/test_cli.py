from pathlib import Path
import subprocess
import sys


def test_cli_help_runs():
    proc = subprocess.run(
        [sys.executable, "bin/ft_netlist_screen.py", "-help"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "UNS-like netlist screener" in proc.stdout


def test_cli_cmd_file_generates_outputs():
    out_dir = Path("tests/output")
    if out_dir.exists():
        for name in [
            "top_uns.log",
            "top_uns.rpt",
            "top_validated.v",
            "spare_cell.sdc",
            "analog_path.sdc",
            "clock_tree_cell.rpt",
        ]:
            p = out_dir / name
            if p.exists():
                p.unlink()

    proc = subprocess.run(
        [sys.executable, "bin/ft_netlist_screen.py", "-file", "tests/fixtures/sample.cmd"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert proc.returncode in {0, 1, 2}
    assert (out_dir / "top_uns.log").exists()
    assert (out_dir / "top_uns.rpt").exists()
    assert (out_dir / "top_validated.v").exists()
    assert (out_dir / "spare_cell.sdc").exists()
    assert (out_dir / "analog_path.sdc").exists()
    assert (out_dir / "clock_tree_cell.rpt").exists()

    log_text = (out_dir / "top_uns.log").read_text(encoding="utf-8")
    assert "Netlist screener v3.0b6 2006/01/11" in log_text
    assert "You should clarify those warning and error issues first before you use the UNS report!" in log_text

    rpt_text = (out_dir / "top_uns.rpt").read_text(encoding="utf-8")
    assert "Design Summary" in rpt_text
    assert "Report : check_cell_connection" in rpt_text

    # Profiling sections (Phase 6)
    assert "Module Reference" in rpt_text
    assert "Cell Reference" in rpt_text
    assert "Primary Port" in rpt_text
    assert "Fan-out Distribution" in rpt_text
    assert "Design Hierarchy" in rpt_text

    # Engineering Rule Check sections
    assert "Report : reference" in rpt_text
    assert "Report : check_sub_design" in rpt_text
    assert "Report : check_timing_arcs" in rpt_text

    # Ref cell area in log (Phase 7)
    log_text2 = (out_dir / "top_uns.log").read_text(encoding="utf-8")
    assert "area:" in log_text2
