from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import TextIO
import re


@dataclass
class LogRecord:
    level: str
    message: str


class Logger:
    def __init__(self, log_path: Path | None = None):
        self._fh: TextIO | None = None
        self.records: list[LogRecord] = []
        if log_path is not None:
            log_path.parent.mkdir(parents=True, exist_ok=True)
            self._fh = log_path.open("w", encoding="utf-8")

    def _emit(self, level: str, message: str) -> None:
        line = f"[{level}] {message}"
        self.records.append(LogRecord(level=level, message=message))
        print(line)
        if self._fh is not None:
            self._fh.write(line + "\n")
            self._fh.flush()

    def section(self, message: str) -> None:
        self._emit("SECTION", message)

    def info(self, message: str) -> None:
        self._emit("INFO", message)

    def warn(self, message: str) -> None:
        self._emit("WARN", message)

    def error(self, message: str) -> None:
        self._emit("ERROR", message)

    def fatal(self, message: str) -> None:
        self._emit("FATAL", message)
        raise SystemExit(1)

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None


def now_stamp() -> str:
    return datetime.now().strftime("%Y/%m/%d-%H:%M:%S")


_CONST_RE = re.compile(r"^\s*(\d+)?'[bBoOdDhH][0-9a-fA-F_xXzZ]+\s*$")


def is_constant_expr(expr: str) -> bool:
    e = expr.strip()
    if e in {"1'b0", "1'b1", "1'bx", "1'bz", "0", "1"}:
        return True
    return bool(_CONST_RE.match(e))


_NET_NAME_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_$]*|\\[^\s]+)\s*(?:\[.*\])?\s*$")


def base_net_name(expr: str) -> str | None:
    m = _NET_NAME_RE.match(expr)
    if not m:
        return None
    return m.group(1)
