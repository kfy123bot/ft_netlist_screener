from __future__ import annotations

from pathlib import Path
import re

from .netlist_db import LibCell, LibDB
from .utils import Logger


_CELL_START_RE = re.compile(r"\bcell\s*\(\s*([A-Za-z_][A-Za-z0-9_$]*)\s*\)\s*\{")
_PIN_START_RE = re.compile(r"\bpin\s*\(\s*([A-Za-z_][A-Za-z0-9_$]*)\s*\)\s*\{")
_DIR_RE = re.compile(r"\bdirection\s*:\s*(input|output|inout|internal)\s*;", re.IGNORECASE)
_AREA_RE = re.compile(r"\barea\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*;", re.IGNORECASE)
_LEAK_RE = re.compile(r"\bcell_leakage_power\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*;", re.IGNORECASE)


def _extract_block(text: str, start_idx: int) -> tuple[str, int]:
    depth = 0
    i = start_idx
    while i < len(text):
        ch = text[i]
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start_idx : i + 1], i + 1
        i += 1
    return text[start_idx:], len(text)


def _parse_lib_batch(
    paths: list[str], source_tag: str, db: LibDB, logger: Logger
) -> None:
    for p in paths:
        path = Path(p)
        if not path.exists():
            logger.warn(f"library file not found: {p}")
            continue
        logger.section(f"lib ({source_tag}): {path}")
        text = path.read_text(encoding="utf-8", errors="ignore")

        idx = 0
        while True:
            m = _CELL_START_RE.search(text, idx)
            if not m:
                break
            cell_name = m.group(1)
            block, next_idx = _extract_block(text, m.end() - 1)
            idx = next_idx

            if cell_name in db.cells and db.source_map.get(cell_name) != source_tag:
                logger.warn(
                    f"cell '{cell_name}' already loaded from "
                    f"'{db.source_map.get(cell_name, '?')}', overriding with '{source_tag}'"
                )

            cell = db.cells.get(cell_name) or LibCell(name=cell_name)

            am = _AREA_RE.search(block)
            if am:
                cell.area = float(am.group(1))

            lm = _LEAK_RE.search(block)
            if lm:
                cell.leakage = float(lm.group(1))

            if "ff(" in block or "latch(" in block:
                cell.is_sequential = True
            if "three_state" in block:
                cell.is_tristate = True

            cell.lib_source = source_tag
            cell.is_pad = source_tag == "iolib"
            cell.is_macro = source_tag == "mlib"

            pidx = 0
            while True:
                pm = _PIN_START_RE.search(block, pidx)
                if not pm:
                    break
                pin_name = pm.group(1)
                pin_block, pin_next = _extract_block(block, pm.end() - 1)
                pidx = pin_next
                dm = _DIR_RE.search(pin_block)
                if dm:
                    cell.pins[pin_name] = dm.group(1).lower()

            db.cells[cell_name] = cell
            db.source_map[cell_name] = source_tag


def parse_lib_files(
    lib_paths: list[str],
    iolib_paths: list[str],
    mlib_paths: list[str],
    logger: Logger,
) -> LibDB:
    db = LibDB()
    _parse_lib_batch(lib_paths, "lib", db, logger)
    _parse_lib_batch(iolib_paths, "iolib", db, logger)
    _parse_lib_batch(mlib_paths, "mlib", db, logger)
    logger.info(f"loaded {len(db.cells)} library cells")
    return db
