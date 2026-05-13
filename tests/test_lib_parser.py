from pathlib import Path

from lib.lib_parser import parse_lib_files
from lib.utils import Logger

FIXTURE = str(Path("tests/fixtures/cells.lib"))


def test_lib_source_tracking_default():
    libdb = parse_lib_files([FIXTURE], [], [], Logger())
    assert libdb.cells["INVX1"].lib_source == "lib"
    assert libdb.cells["INVX1"].is_pad is False
    assert libdb.cells["INVX1"].is_macro is False
    assert libdb.source_map["INVX1"] == "lib"


def test_lib_source_tracking_iolib():
    libdb = parse_lib_files([], [FIXTURE], [], Logger())
    assert libdb.cells["INVX1"].lib_source == "iolib"
    assert libdb.cells["INVX1"].is_pad is True
    assert libdb.cells["INVX1"].is_macro is False


def test_lib_source_tracking_mlib():
    libdb = parse_lib_files([], [], [FIXTURE], Logger())
    assert libdb.cells["NAND2X1"].lib_source == "mlib"
    assert libdb.cells["NAND2X1"].is_pad is False
    assert libdb.cells["NAND2X1"].is_macro is True


def test_lib_source_override_warns():
    logger = Logger()
    libdb = parse_lib_files([FIXTURE], [FIXTURE], [], logger)
    assert libdb.cells["INVX1"].lib_source == "iolib"
    warn_msgs = [r.message for r in logger.records if r.level == "WARN"]
    assert any("already loaded" in m for m in warn_msgs)
