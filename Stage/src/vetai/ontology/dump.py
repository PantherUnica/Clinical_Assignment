"""Reads a Postgres dump one line at a time. The dumps are up to 16 GB and are never loaded whole."""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator

_COPY = re.compile(rb"COPY (\S+) \((.*)\) FROM stdin;\r?\n?")
_ESCAPE = re.compile(rb"\x5c(.)", re.DOTALL)
_CONTROL = {b"b": b"\b", b"f": b"\f", b"n": b"\n", b"r": b"\r", b"t": b"\t", b"v": b"\v"}


class DumpError(ValueError):
    """The dump is cut short."""


def lines(source: Iterable[bytes]) -> Iterator[tuple[str, tuple[str, ...], bytes | None]]:
    """(table, columns, row) for every row, and the same with no row once as each table starts."""
    table = ""
    columns: tuple[str, ...] = ()
    for line in source:
        if not table:
            if match := _COPY.fullmatch(line):
                table = match[1].decode()
                columns = tuple(c.strip('"') for c in match[2].decode().split(", "))
                yield table, columns, None
        elif line.rstrip(b"\r\n") == rb"\.":
            table = ""
        else:
            yield table, columns, line
    if table:
        raise DumpError(f"the dump ends in the middle of {table}")


def fields(line: bytes) -> list[str | None]:
    """The values of one row."""
    return [
        None if value == rb"\N" else _ESCAPE.sub(lambda m: _CONTROL.get(m[1], m[1]), value).decode()
        for value in line.rstrip(b"\n").split(b"\t")
    ]
